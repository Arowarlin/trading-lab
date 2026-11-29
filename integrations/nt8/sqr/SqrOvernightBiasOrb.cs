// SqrOvernightBiasOrb.cs · Estrategia 3 de Matteo Cantie (SQR Capital): ORB con sesgo de la noche.
// Reglas: docs/futures/research/SQR_3_estrategias.md §3. SOLO cuentas Sim*, Playback* o DEMO*. NO COMPILADO
// por Claude (lo compila el operador con F5).
//
// NQ/MNQ, 15 min, largos y cortos, una operación al día.
// * Rango nocturno: 23:00 CT del día anterior -> 8:30 CT. Apertura de las 8:30 en el tercio superior -> solo
//   largos; en el inferior -> solo cortos; en el central -> no se opera.
// * Rango de apertura: la vela de 8:30-8:45 CT. Entrada: una vela de 15 min cierra por encima del máximo (largo) o
//   por debajo del mínimo (corto) con ADX(14) > 20 -> entrada en la apertura de la siguiente. Último cierre de
//   señal: 14:00 CT.
// * Stop = 30 % de la media de 15 sesiones del ATR(14) diario; objetivo = 3 × stop; salida a las 14:30 CT.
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
    public class SqrOvernightBiasOrb : Strategy
    {
        private TimeZoneInfo ct;
        private DateTime onDay = DateTime.MinValue, orDay = DateTime.MinValue;
        private double onHigh, onLow, orHigh, orLow, stopPts;
        private int bias;
        private bool traded;
        private ADX adx;
        private SMA atrAvg;

        [NinjaScriptProperty, Range(1, 50)] public int Quantity { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int AdxPeriod { get; set; }
        [NinjaScriptProperty] public double AdxMin { get; set; }
        [NinjaScriptProperty] public double StopAtrFraction { get; set; }
        [NinjaScriptProperty] public double RewardMultiple { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int AtrPeriod { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int AtrAvgSessions { get; set; }

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "SqrOvernightBiasOrb";
                Calculate = Calculate.OnBarClose;
                EntriesPerDirection = 1;
                EntryHandling = EntryHandling.AllEntries;
                IsExitOnSessionCloseStrategy = true;
                ExitOnSessionCloseSeconds = 30;
                BarsRequiredToTrade = 20;
                Quantity = 5;
                AdxPeriod = 14;
                AdxMin = 20;
                StopAtrFraction = 0.30;
                RewardMultiple = 3.0;
                AtrPeriod = 14;
                AtrAvgSessions = 15;
            }
            else if (State == State.Configure)
            {
                AddDataSeries(BarsPeriodType.Day, 1);      // [1] ATR diario
            }
            else if (State == State.DataLoaded)
            {
                string acct = Account.Name ?? "";
                if (!(acct.StartsWith("Sim") || acct.StartsWith("Playback") || acct.StartsWith("DEMO")))
                    throw new Exception("SqrOvernightBiasOrb solo funciona en cuentas Sim, Playback o DEMO (cuenta: " + acct + ")");
                ct = TimeZoneInfo.FindSystemTimeZoneById("Central Standard Time");
                adx = ADX(AdxPeriod);
                atrAvg = SMA(ATR(BarsArray[1], AtrPeriod), AtrAvgSessions);
            }
        }

        private DateTime ToCt(DateTime t)
        {
            return TimeZoneInfo.ConvertTime(DateTime.SpecifyKind(t, DateTimeKind.Unspecified),
                NinjaTrader.Core.Globals.GeneralOptions.TimeZoneInfo, ct);
        }

        protected override void OnBarUpdate()
        {
            if (BarsInProgress != 0 || CurrentBars[0] < BarsRequiredToTrade) return;
            DateTime closeCt = ToCt(Time[0]);
            DateTime start = closeCt.AddMinutes(-15);
            TimeSpan s = start.TimeOfDay;
            TimeSpan tod = closeCt.TimeOfDay;

            if (Position.MarketPosition != MarketPosition.Flat)
            {
                if (tod >= new TimeSpan(14, 30, 0))
                {
                    if (Position.MarketPosition == MarketPosition.Long) ExitLong("Tiempo", "OnBiasLong");
                    else ExitShort("Tiempo", "OnBiasShort");
                }
                return;
            }

            // rango nocturno: velas que empiezan entre las 23:00 CT y las 8:29 CT del día siguiente
            if (s >= new TimeSpan(23, 0, 0))
            {
                DateTime d = start.Date.AddDays(1);
                if (d != onDay) { onDay = d; onHigh = double.MinValue; onLow = double.MaxValue; }
                onHigh = Math.Max(onHigh, High[0]); onLow = Math.Min(onLow, Low[0]);
                return;
            }
            if (s < new TimeSpan(8, 30, 0))
            {
                if (start.Date == onDay) { onHigh = Math.Max(onHigh, High[0]); onLow = Math.Min(onLow, Low[0]); }
                return;
            }
            // vela del rango de apertura 8:30-8:45 CT: sesgo con la apertura de las 8:30
            if (s == new TimeSpan(8, 30, 0))
            {
                orDay = start.Date; traded = false; bias = 0;
                orHigh = High[0]; orLow = Low[0];
                if (start.Date == onDay && onHigh > onLow && CurrentBars[1] > AtrPeriod + AtrAvgSessions)
                {
                    double pos = (Open[0] - onLow) / (onHigh - onLow);
                    bias = pos >= 2.0 / 3.0 ? 1 : (pos <= 1.0 / 3.0 ? -1 : 0);
                    stopPts = StopAtrFraction * atrAvg[0];
                }
                return;
            }
            if (start.Date != orDay || traded || bias == 0 || tod > new TimeSpan(14, 0, 0)) return;
            if (adx[0] <= AdxMin) return;

            double stopTicks = Math.Max(1, Math.Round(stopPts / TickSize));
            if (bias > 0 && Close[0] > orHigh)
            {
                SetStopLoss("OnBiasLong", CalculationMode.Ticks, stopTicks, false);
                SetProfitTarget("OnBiasLong", CalculationMode.Ticks, stopTicks * RewardMultiple);
                EnterLong(Quantity, "OnBiasLong");
                traded = true;
            }
            else if (bias < 0 && Close[0] < orLow)
            {
                SetStopLoss("OnBiasShort", CalculationMode.Ticks, stopTicks, false);
                SetProfitTarget("OnBiasShort", CalculationMode.Ticks, stopTicks * RewardMultiple);
                EnterShort(Quantity, "OnBiasShort");
                traded = true;
            }
        }
    }
}
