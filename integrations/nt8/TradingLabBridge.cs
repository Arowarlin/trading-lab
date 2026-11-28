// TradingLabBridge.cs · FUT-J4 · COMPILADO en NinjaTrader 8.1.9.1 y probado en Playback101 (2026-11-28, FUT-J4b).
// Solo cuentas de simulación: Sim*, Playback* o DEMO* (cuenta demo de la conexión «Simulation»).
// Lee intents de <BridgeDir>\outbox, los envía con el enfoque NO gestionado (SubmitOrderUnmanaged) y escribe
// un ack en inbox. FUT-J4c: el stop y el objetivo se colocan DESPUÉS del fill de la entrada, a la misma
// distancia en puntos que tenía el intent respecto a su entry_price (no al precio de referencia), y se
// escribe <id>.fill.json con el precio de fill, stop y objetivo. Rechaza cualquier cuenta que no empiece por
// "Sim", "Playback" o "DEMO" y cualquier intent por encima de MaxContracts.
#region Using declarations
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using NinjaTrader.Cbi;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.Strategies;
#endregion

namespace NinjaTrader.NinjaScript.Strategies
{
    public class TradingLabBridge : Strategy
    {
        private class PendingExit
        {
            public string Id;
            public bool IsLong;
            public int Qty;
            public double StopDist;
            public double TargetDist;   // 0 = sin objetivo
            public OrderAction ExitAction;
        }

        private string outbox, inbox;
        private DateTime lastPoll = DateTime.MinValue;
        private readonly Dictionary<string, PendingExit> pending = new Dictionary<string, PendingExit>();

        [NinjaScriptProperty] public string BridgeDir { get; set; }
        [NinjaScriptProperty] public int MaxContracts { get; set; }

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "TradingLabBridge";
                Calculate = Calculate.OnEachTick;
                IsUnmanaged = true;                       // solo métodos no gestionados
                BridgeDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                                         "TradingLab", "nt8_bridge");
                MaxContracts = 5;
            }
            else if (State == State.Configure)
            {
                outbox = Path.Combine(BridgeDir, "outbox");
                inbox = Path.Combine(BridgeDir, "inbox");
                Directory.CreateDirectory(outbox);
                Directory.CreateDirectory(inbox);
            }
            else if (State == State.DataLoaded)
            {
                string acct = Account.Name ?? "";
                if (!(acct.StartsWith("Sim") || acct.StartsWith("Playback") || acct.StartsWith("DEMO")))
                    throw new Exception("TradingLabBridge solo funciona en cuentas Sim, Playback o DEMO (cuenta: " + acct + ")");
            }
        }

        protected override void OnBarUpdate()
        {
            if (State != State.Realtime || (DateTime.Now - lastPoll).TotalSeconds < 1) return;
            lastPoll = DateTime.Now;
            foreach (string file in Directory.GetFiles(outbox, "*.json"))
            {
                string id = Path.GetFileNameWithoutExtension(file);
                string ack;
                try
                {
                    var json = File.ReadAllText(file);
                    int qty = int.Parse(Extract(json, "qty"));
                    string side = Extract(json, "side");
                    double entryRef = double.Parse(Extract(json, "entry_price"), CultureInfo.InvariantCulture);
                    double stop = double.Parse(Extract(json, "stop_price"), CultureInfo.InvariantCulture);
                    if (qty < 1 || qty > MaxContracts) throw new Exception("qty fuera de límites");
                    if (side != "buy" && side != "sell") throw new Exception("side desconocido: " + side);
                    bool isLong = side == "buy";
                    double stopDist = isLong ? entryRef - stop : stop - entryRef;
                    if (stopDist <= 0) throw new Exception("stop en el lado equivocado de la entrada");
                    double targetDist = 0;
                    string target = Extract(json, "target_price");
                    if (target != "null" && target != "")
                    {
                        double tgt = double.Parse(target, CultureInfo.InvariantCulture);
                        targetDist = isLong ? tgt - entryRef : entryRef - tgt;
                        if (targetDist <= 0) throw new Exception("objetivo en el lado equivocado de la entrada");
                    }
                    string entryName = "TL-entry-" + id;
                    pending[entryName] = new PendingExit
                    {
                        Id = id, IsLong = isLong, Qty = qty, StopDist = stopDist, TargetDist = targetDist,
                        ExitAction = isLong ? OrderAction.Sell : OrderAction.BuyToCover
                    };
                    SubmitOrderUnmanaged(0, isLong ? OrderAction.Buy : OrderAction.SellShort, OrderType.Market,
                                         qty, 0, 0, "", entryName);
                    ack = "{\"intent_id\":\"" + id + "\",\"status\":\"submitted_sim\",\"account\":\"" + Account.Name + "\"}";
                }
                catch (Exception ex)
                {
                    ack = "{\"intent_id\":\"" + id + "\",\"status\":\"rejected\",\"error\":\"" + ex.Message.Replace("\"", "'") + "\"}";
                }
                File.WriteAllText(Path.Combine(inbox, id + ".ack.json"), ack);
                File.Move(file, file + ".done");
            }
        }

        // Tras el fill completo de la entrada: stop y objetivo OCO a la distancia del intent, desde el fill.
        protected override void OnExecutionUpdate(Execution execution, string executionId, double price, int quantity,
                                                  MarketPosition marketPosition, string orderId, DateTime time)
        {
            if (execution == null || execution.Order == null) return;
            PendingExit p;
            if (!pending.TryGetValue(execution.Order.Name, out p)) return;
            if (execution.Order.OrderState != OrderState.Filled) return;
            pending.Remove(execution.Order.Name);

            double fill = execution.Order.AverageFillPrice;
            string oco = "TL-" + p.Id;
            double stopPx = Instrument.MasterInstrument.RoundToTickSize(p.IsLong ? fill - p.StopDist : fill + p.StopDist);
            SubmitOrderUnmanaged(0, p.ExitAction, OrderType.StopMarket, p.Qty, 0, stopPx, oco, "TL-stop-" + p.Id);
            string targetTxt = "null";
            if (p.TargetDist > 0)
            {
                double tgtPx = Instrument.MasterInstrument.RoundToTickSize(p.IsLong ? fill + p.TargetDist : fill - p.TargetDist);
                SubmitOrderUnmanaged(0, p.ExitAction, OrderType.Limit, p.Qty, tgtPx, 0, oco, "TL-target-" + p.Id);
                targetTxt = tgtPx.ToString(CultureInfo.InvariantCulture);
            }
            File.WriteAllText(Path.Combine(inbox, p.Id + ".fill.json"),
                "{\"intent_id\":\"" + p.Id + "\",\"status\":\"filled_sim\",\"account\":\"" + Account.Name +
                "\",\"fill_price\":" + fill.ToString(CultureInfo.InvariantCulture) +
                ",\"stop_price\":" + stopPx.ToString(CultureInfo.InvariantCulture) +
                ",\"target_price\":" + targetTxt + "}");
        }

        // Extractor mínimo de un campo plano del JSON del puente (sin dependencias externas).
        private static string Extract(string json, string key)
        {
            int i = json.IndexOf("\"" + key + "\":", StringComparison.Ordinal);
            if (i < 0) return "";
            int s = i + key.Length + 3;
            while (s < json.Length && json[s] == ' ') s++;
            bool quoted = json[s] == '"';
            if (quoted) s++;
            int e = s;
            while (e < json.Length && (quoted ? json[e] != '"' : json[e] != ',' && json[e] != '}')) e++;
            return json.Substring(s, e - s).Trim();
        }
    }
}
