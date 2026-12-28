using System.Net.Http.Json;
using System.Net.Http.Headers;

namespace AtlasRag;

public sealed class ChromaAdapterClient(HttpClient http)
{
    private readonly string _url = (Environment.GetEnvironmentVariable("ATLASGPT_CHROMA_ADAPTER_URL") ?? "http://127.0.0.1:8091").TrimEnd('/');
    private readonly string _token = Environment.GetEnvironmentVariable("ATLASGPT_INTERNAL_TOKEN") ?? "";

    private HttpRequestMessage Create(HttpMethod method, string path, object? body = null)
    {
        var request = new HttpRequestMessage(method, _url + path);
        request.Headers.Add("X-Atlas-Internal-Token", _token);
        if (body is not null) request.Content = JsonContent.Create(body);
        return request;
    }

    public async Task UpsertAsync(IReadOnlyList<ChunkRecord> chunks, List<List<float>> vectors,
        string source, int userId, CancellationToken ct)
    {
        using var request = Create(HttpMethod.Post, "/internal/chroma/upsert",
            new { chunks = chunks.Select(c => new { text = c.Text, page = c.Page }), embeddings = vectors, source, user_id = userId });
        using var response = await http.SendAsync(request, ct);
        response.EnsureSuccessStatusCode();
    }

    public async Task<IReadOnlyList<RetrievedChunk>> SearchAsync(List<float> embedding, int userId,
        int nResults, string[] source, CancellationToken ct)
    {
        using var request = Create(HttpMethod.Post, "/internal/chroma/search",
            new { embedding, user_id = userId, n_results = nResults, source });
        using var response = await http.SendAsync(request, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<List<RetrievedChunk>>(cancellationToken: ct) ?? [];
    }
}
