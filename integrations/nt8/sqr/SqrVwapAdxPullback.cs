// SqrVwapAdxPullback.cs · Estrategia 2 de Matteo Cantie (SQR Capital): retroceso al VWAP con filtro ADX.
// Reglas: docs/futures/research/SQR_3_estrategias.md §2. SOLO cuentas Sim*, Playback* o DEMO*. NO COMPILADO
// por Claude (lo compila el operador con F5).
//
// NQ/MNQ, 1 min, solo largos. Una operación al día (la fuente no lo dice: se fija aquí).
// 1. Rango de apertura 8:30-9:00 CT.  2. Una vela cierra por encima del máximo del rango (arma).
// 3. El precio toca el VWAP (mínimo <= VWAP).  4. Una vela cierra por encima del VWAP con ADX(14) > 20 y que NO
//    sube respecto a la vela anterior -> largo en la apertura de la siguiente (2, 3 y 4 pueden ser la misma vela).
// Salida: objetivo = máximo de las 5 últimas velas; stop = mínimo de las 20 últimas; o a las 14:55 CT.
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
    public class SqrVwapAdxPullback : Strategy
    {
        private TimeZoneInfo ct;
        private DateTime curDay = DateTime.MinValue;
        private double cumPv, cumV, vwap = double.NaN, orHigh = double.MinValue;
        private bool armed, touched, tradedToday;
        private ADX adx;

        [NinjaScriptProperty, Range(1, 50)] public int Quantity { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int AdxPeriod { get; set; }
        [NinjaScriptProperty] public double AdxMin { get; set; }
        [NinjaScriptProperty, Range(1, 100)] public int TargetLookback { get; set; }
        [NinjaScriptProperty, Range(1, 200)] public int StopLookback { get; set; }

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "SqrVwapAdxPullback";
                Calculate = Calculate.OnBarClose;
                EntriesPerDirection = 1;
                EntryHandling = EntryHandling.AllEntries;
                IsExitOnSessionCloseStrategy = true;
                ExitOnSessionCloseSeconds = 30;
                BarsRequiredToTrade = 30;
                Quantity = 5;
                AdxPeriod = 14;
                AdxMin = 20;
                TargetLookback = 5;
                StopLookback = 20;
            }
            else if (State == State.DataLoaded)
            {
                string acct = Account.Name ?? "";
                if (!(acct.StartsWith("Sim") || acct.StartsWith("Playback") || acct.StartsWith("DEMO")))
                    throw new Exception("SqrVwapAdxPullback solo funciona en cuentas Sim, Playback o DEMO (cuenta: " + acct + ")");
                ct = TimeZoneInfo.FindSystemTimeZoneById("Central Standard Time");
                adx = ADX(AdxPeriod);
            }
        }

        private DateTime ToCt(DateTime t)
        {
            return TimeZoneInfo.ConvertTime(DateTime.SpecifyKind(t, DateTimeKind.Unspecified),
                NinjaTrader.Core.Globals.GeneralOptions.TimeZoneInfo, ct);
        }

        protected override void OnBarUpdate()
        {
            if (BarsInProgress != 0) return;
            DateTime closeCt = ToCt(Time[0]);
            DateTime start = closeCt.AddMinutes(-1);
            if (start.Date != curDay)                       // nuevo día a medianoche CT: VWAP y estado a cero
            {
                curDay = start.Date;
                cumPv = 0; cumV = 0;
                orHigh = double.MinValue;
                armed = false; touched = false; tradedToday = false;
            }
            double typical = (High[0] + Low[0] + Close[0]) / 3.0;
            cumPv += typical * Volume[0];
            cumV += Volume[0];
            if (cumV > 0) vwap = cumPv / cumV;
            if (CurrentBar < BarsRequiredToTrade || double.IsNaN(vwap)) return;

            TimeSpan s = start.TimeOfDay;
            TimeSpan tod = closeCt.TimeOfDay;
            if (Position.MarketPosition == MarketPosition.Long)
            {
                if (tod >= new TimeSpan(14, 55, 0)) ExitLong("Tiempo", "VwapAdx");
                return;
            }
            if (s >= new TimeSpan(8, 30, 0) && s < new TimeSpan(9, 0, 0))
            {
                orHigh = Math.Max(orHigh, High[0]);         // rango de apertura 8:30-9:00 CT
                return;
            }
            if (s < new TimeSpan(9, 0, 0) || tod >= new TimeSpan(14, 30, 0) || tradedToday || orHigh == double.MinValue)
                return;

            if (!armed && Close[0] > orHigh) armed = true;
            if (armed && Low[0] <= vwap) touched = true;
            bool adxOk = adx[0] > AdxMin && adx[0] <= adx[1];
            if (armed && touched && Close[0] > vwap && adxOk)
            {
                double target = MAX(High, TargetLookback)[0];
                double stop = MIN(Low, StopLookback)[0];
                if (target <= Close[0] + TickSize || stop >= Close[0] - TickSize)
                    return;                                 // objetivo o stop sin sentido: se espera otra vela
                SetProfitTarget("VwapAdx", CalculationMode.Price, target);
                SetStopLoss("VwapAdx", CalculationMode.Price, stop, false);
                EnterLong(Quantity, "VwapAdx");
                tradedToday = true;
            }
        }
    }
}
