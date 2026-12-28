using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace MarketHelper;

public sealed record MarketListing(uint Price, int Quantity, bool Hq, string World, string Retainer);

public sealed record MarketData(
    uint ItemId,
    uint MinNq,
    uint MinHq,
    float VelocityNq,
    float VelocityHq,
    float AvgSoldNq,
    float AvgSoldHq,
    IReadOnlyList<MarketListing> Listings,
    DateTime Fetched,
    DateTime LastUpload,
    bool NoData);

/// <summary>
/// Fetches prices from the public Universalis API on a background task. Sends only item ids and a world or
/// data-centre name. At most one request every 2 seconds, up to 100 ids per request, results kept 10 minutes.
/// </summary>
public sealed class PriceService : IDisposable
{
    public static readonly TimeSpan CacheTime = TimeSpan.FromMinutes(10);
    private static readonly TimeSpan MinGap = TimeSpan.FromSeconds(2);
    private const int BatchSize = 100;
    private const int ListingCount = 20;
    private const int HistoryCount = 10;

    private readonly HttpClient http;
    private readonly CancellationTokenSource cts = new();
    private readonly SemaphoreSlim signal = new(0);
    private readonly object queueLock = new();
    private readonly List<(string Scope, uint Id)> queue = new();
    private readonly ConcurrentDictionary<(string, uint), MarketData> cache = new();
    private readonly Task worker;
    private DateTime lastRequest = DateTime.MinValue;

    private volatile string status = "No prices fetched yet.";
    private int version;

    /// <summary>Goes up each time new prices arrive; poll it from the framework thread.</summary>
    public int Version => Volatile.Read(ref version);
    public string Status => status;
    public DateTime LastSuccess { get; private set; } = DateTime.MinValue;

    public int Pending
    {
        get { lock (queueLock) return queue.Count; }
    }

    public PriceService()
    {
        http = new HttpClient { Timeout = TimeSpan.FromSeconds(20) };
        http.DefaultRequestHeaders.UserAgent.ParseAdd("MarketHelper-Dalamud-Plugin");
        worker = Task.Run(() => Loop(cts.Token));
    }

    public MarketData? Get(string scope, uint itemId)
        => cache.TryGetValue((scope, itemId), out var d) ? d : null;

    /// <summary>Queues items for a price check. Items fetched within <paramref name="maxAge"/> are skipped.</summary>
    public int Request(string scope, IEnumerable<uint> itemIds, TimeSpan maxAge)
    {
        if (string.IsNullOrWhiteSpace(scope)) return 0;
        var now = DateTime.UtcNow;
        var added = 0;
        lock (queueLock)
        {
            var queued = queue.Where(q => q.Scope == scope).Select(q => q.Id).ToHashSet();
            foreach (var id in itemIds.Distinct())
            {
                if (id == 0 || queued.Contains(id)) continue;
                if (cache.TryGetValue((scope, id), out var d) && now - d.Fetched < maxAge) continue;
                queue.Add((scope, id));
                added++;
            }
        }
        if (added > 0) signal.Release();
        return added;
    }

    private async Task Loop(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            try
            {
                await signal.WaitAsync(ct).ConfigureAwait(false);
                while (!ct.IsCancellationRequested)
                {
                    string scope;
                    List<uint> batch;
                    lock (queueLock)
                    {
                        if (queue.Count == 0) break;
                        scope = queue[0].Scope;
                        batch = queue.Where(q => q.Scope == scope).Take(BatchSize).Select(q => q.Id).ToList();
                        var set = batch.ToHashSet();
                        queue.RemoveAll(q => q.Scope == scope && set.Contains(q.Id));
                    }

                    var wait = lastRequest + MinGap - DateTime.UtcNow;
                    if (wait > TimeSpan.Zero) await Task.Delay(wait, ct).ConfigureAwait(false);
                    lastRequest = DateTime.UtcNow;
                    await Fetch(scope, batch, ct).ConfigureAwait(false);
                }
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                return;
            }
            catch (Exception e)
            {
                status = $"Price check failed: {e.Message}";
                Plugin.Log.Warning(e, "Universalis request failed");
            }
        }
    }

    private async Task Fetch(string scope, List<uint> ids, CancellationToken ct)
    {
        status = $"Checking {ids.Count} item price{(ids.Count == 1 ? "" : "s")} on {scope}...";
        var url = $"https://universalis.app/api/v2/{Uri.EscapeDataString(scope)}/{string.Join(",", ids)}" +
                  $"?listings={ListingCount}&entries={HistoryCount}";
        try
        {
            using var resp = await http.GetAsync(url, ct).ConfigureAwait(false);
            if ((int)resp.StatusCode == 404)
            {
                // Unknown or unsellable item(s): remember that, so we don't keep asking.
                var t = DateTime.UtcNow;
                foreach (var id in ids)
                    cache[(scope, id)] = new MarketData(id, 0, 0, 0, 0, 0, 0, Array.Empty<MarketListing>(), t, DateTime.MinValue, true);
                status = $"No market data for {ids.Count} item(s) on {scope}.";
                Interlocked.Increment(ref version);
                return;
            }
            if (!resp.IsSuccessStatusCode)
            {
                status = $"Universalis answered {(int)resp.StatusCode}. Try again later.";
                Plugin.Log.Warning($"Universalis HTTP {(int)resp.StatusCode} for {ids.Count} ids on {scope}");
                if ((int)resp.StatusCode == 429) lastRequest = DateTime.UtcNow.AddSeconds(10);
                return;
            }
            await using var stream = await resp.Content.ReadAsStreamAsync(ct).ConfigureAwait(false);
            using var doc = await JsonDocument.ParseAsync(stream, cancellationToken: ct).ConfigureAwait(false);
            var now = DateTime.UtcNow;
            var root = doc.RootElement;
            var seen = new HashSet<uint>();

            if (root.TryGetProperty("items", out var items) && items.ValueKind == JsonValueKind.Object)
            {
                foreach (var p in items.EnumerateObject())
                {
                    var d = Parse(p.Value, now);
                    if (d == null) continue;
                    cache[(scope, d.ItemId)] = d;
                    seen.Add(d.ItemId);
                }
            }
            else if (root.TryGetProperty("itemID", out _))
            {
                // A request for a single item returns that item directly.
                var d = Parse(root, now);
                if (d != null) { cache[(scope, d.ItemId)] = d; seen.Add(d.ItemId); }
            }

            // Items Universalis doesn't know (or can't be sold) get an empty entry so we don't ask again right away.
            foreach (var id in ids.Where(i => !seen.Contains(i)))
                cache[(scope, id)] = new MarketData(id, 0, 0, 0, 0, 0, 0, Array.Empty<MarketListing>(), now, DateTime.MinValue, true);

            LastSuccess = DateTime.Now;
            status = $"Prices updated {DateTime.Now:HH:mm} ({scope}).";
            Interlocked.Increment(ref version);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception e)
        {
            status = $"Price check failed: {e.Message}";
            Plugin.Log.Warning(e, "Universalis request failed");
        }
    }

    private static MarketData? Parse(JsonElement e, DateTime now)
    {
        if (!e.TryGetProperty("itemID", out var idEl) || !idEl.TryGetUInt32(out var id)) return null;
        var listings = new List<MarketListing>();
        if (e.TryGetProperty("listings", out var ls) && ls.ValueKind == JsonValueKind.Array)
        {
            foreach (var l in ls.EnumerateArray())
            {
                listings.Add(new MarketListing(
                    U32(l, "pricePerUnit"),
                    (int)U32(l, "quantity"),
                    l.TryGetProperty("hq", out var hq) && hq.ValueKind == JsonValueKind.True,
                    Str(l, "worldName"),
                    Str(l, "retainerName")));
            }
        }
        var upload = e.TryGetProperty("lastUploadTime", out var up) && up.TryGetInt64(out var ms) && ms > 0
            ? DateTimeOffset.FromUnixTimeMilliseconds(ms).LocalDateTime
            : DateTime.MinValue;
        return new MarketData(id, U32(e, "minPriceNQ"), U32(e, "minPriceHQ"),
            F(e, "nqSaleVelocity"), F(e, "hqSaleVelocity"), F(e, "averagePriceNQ"), F(e, "averagePriceHQ"),
            listings, now, upload, false);
    }

    private static uint U32(JsonElement e, string name)
    {
        if (!e.TryGetProperty(name, out var v) || v.ValueKind != JsonValueKind.Number) return 0;
        return v.TryGetUInt32(out var u) ? u : (uint)Math.Clamp(v.GetDouble(), 0, uint.MaxValue);
    }

    private static float F(JsonElement e, string name)
        => e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.Number ? (float)v.GetDouble() : 0f;

    private static string Str(JsonElement e, string name)
        => e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() ?? string.Empty : string.Empty;

    public void Dispose()
    {
        cts.Cancel();
        try { signal.Release(); } catch { }
        try { worker.Wait(TimeSpan.FromSeconds(2)); } catch { }
        http.Dispose();
        cts.Dispose();
        signal.Dispose();
    }
}
