// SqrVaultBreak.cs · Estrategia 1 de Matteo Cantie (SQR Capital), entrevista de Chart Fanatics (IQ Capital).
// Reglas: docs/futures/research/SQR_3_estrategias.md §1. SOLO cuentas Sim*, Playback* o DEMO*. NO COMPILADO
// por Claude (lo compila el operador con F5). Nada de cuentas reales.
//
// NQ/MNQ, 30 min, solo largos.
// * Ruido: apertura de la sesión a medianoche CT + 30 % de la media de 15 sesiones del ATR(14) diario.
// * Entrada: una barra de 30 min cierra por encima del ruido Y del VWAP (desde medianoche CT), con cierre entre
//   las 10:00 y las 14:00 CT -> largo en la apertura de la siguiente. Hasta 3 operaciones al día.
// * Salida: objetivo 40 puntos (800 USD por NQ), stop 75 puntos (1.500 USD por NQ) o a las 14:30 CT.
#region Using declarations
using System;
using System.ComponentModel.DataAnnotations;
using NinjaTrader.Cbi;
using NinjaTrader.Data;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.Indicators;
using NinjaTrader.NinjaScript.Strategies;
#endregion

namespace NinjaTrader.NinjaScript.Strategies
{
    public class SqrVaultBreak : Strategy
    {
        private TimeZoneInfo ct;
        private DateTime curDay = DateTime.MinValue;
        private double cumPv, cumV, vwap = double.NaN, noiseUp = double.NaN;
        private int tradesToday;
        private SMA atrAvg;

        [NinjaScriptProperty, Range(1, 50)] public int Quantity { get; set; }
        [NinjaScriptProperty] public double NoiseFraction { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int AtrPeriod { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int AtrAvgSessions { get; set; }
        [NinjaScriptProperty] public double TakeProfitPoints { get; set; }
        [NinjaScriptProperty] public double StopLossPoints { get; set; }
        [NinjaScriptProperty, Range(1, 10)] public int MaxTradesPerDay { get; set; }

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "SqrVaultBreak";
                Calculate = Calculate.OnBarClose;
                EntriesPerDirection = 1;
                EntryHandling = EntryHandling.AllEntries;
                IsExitOnSessionCloseStrategy = true;
                ExitOnSessionCloseSeconds = 30;
                BarsRequiredToTrade = 2;
                Quantity = 5;              // 5 MNQ, el tamaño que propone la fuente para la evaluación
                NoiseFraction = 0.30;
                AtrPeriod = 14;
                AtrAvgSessions = 15;
                TakeProfitPoints = 40;     // 800 USD por NQ (20 USD/punto)
                StopLossPoints = 75;       // 1.500 USD por NQ
                MaxTradesPerDay = 3;
            }
            else if (State == State.Configure)
            {
                AddDataSeries(BarsPeriodType.Minute, 1);   // [1] VWAP y apertura de medianoche
                AddDataSeries(BarsPeriodType.Day, 1);      // [2] ATR diario
            }
            else if (State == State.DataLoaded)
            {
                string acct = Account.Name ?? "";
                if (!(acct.StartsWith("Sim") || acct.StartsWith("Playback") || acct.StartsWith("DEMO")))
                    throw new Exception("SqrVaultBreak solo funciona en cuentas Sim, Playback o DEMO (cuenta: " + acct + ")");
                ct = TimeZoneInfo.FindSystemTimeZoneById("Central Standard Time");
                atrAvg = SMA(ATR(BarsArray[2], AtrPeriod), AtrAvgSessions);
                SetProfitTarget(CalculationMode.Ticks, Math.Round(TakeProfitPoints / TickSize));
                SetStopLoss(CalculationMode.Ticks, Math.Round(StopLossPoints / TickSize));
            }
        }

        private DateTime ToCt(DateTime t)
        {
            return TimeZoneInfo.ConvertTime(DateTime.SpecifyKind(t, DateTimeKind.Unspecified),
                NinjaTrader.Core.Globals.GeneralOptions.TimeZoneInfo, ct);
        }

        protected override void OnBarUpdate()
        {
            if (BarsInProgress == 1)
            {
                DateTime start = ToCt(Times[1][0]).AddMinutes(-1);       // inicio de la vela de 1 min en CT
                if (start.Date != curDay)
                {
                    curDay = start.Date;
                    cumPv = 0; cumV = 0; tradesToday = 0;
                    double midnightOpen = Opens[1][0];
                    noiseUp = CurrentBars[2] > AtrPeriod + AtrAvgSessions
                        ? midnightOpen + NoiseFraction * atrAvg[0] : double.NaN;
                }
                double typical = (Highs[1][0] + Lows[1][0] + Closes[1][0]) / 3.0;
                cumPv += typical * Volumes[1][0];
                cumV += Volumes[1][0];
                if (cumV > 0) vwap = cumPv / cumV;
                return;
            }
            if (BarsInProgress != 0 || CurrentBars[0] < BarsRequiredToTrade || double.IsNaN(noiseUp) || double.IsNaN(vwap))
                return;

            TimeSpan tod = ToCt(Time[0]).TimeOfDay;                     // cierre de la barra de 30 min en CT
            if (Position.MarketPosition == MarketPosition.Long)
            {
                if (tod >= new TimeSpan(14, 30, 0)) ExitLong("Tiempo", "VaultBreak");
                return;
            }
            if (tod < new TimeSpan(10, 0, 0) || tod >= new TimeSpan(14, 30, 0) || tradesToday >= MaxTradesPerDay)
                return;
            if (Close[0] > noiseUp && Close[0] > vwap)
            {
                EnterLong(Quantity, "VaultBreak");
                tradesToday++;
            }
        }
    }
}
