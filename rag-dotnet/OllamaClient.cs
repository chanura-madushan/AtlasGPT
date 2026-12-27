using System.Net.Http.Json;
using System.Text.Json.Serialization;

namespace AtlasRag;

public sealed class OllamaClient(HttpClient http)
{
    private readonly string _url = (Environment.GetEnvironmentVariable("OLLAMA_URL") ?? "http://localhost:11434").TrimEnd('/');
    private readonly string _model = Environment.GetEnvironmentVariable("OLLAMA_EMBEDDING_MODEL") ?? "nomic-embed-text";

    public async Task<List<List<float>>> EmbedAsync(IReadOnlyList<string> texts, CancellationToken ct)
    {
        var result = new List<List<float>>();
        foreach (var batch in texts.Chunk(32))
        {
            using var response = await http.PostAsJsonAsync($"{_url}/api/embed",
                new { model = _model, input = batch }, ct);
            response.EnsureSuccessStatusCode();
            var payload = await response.Content.ReadFromJsonAsync<EmbedResponse>(cancellationToken: ct)
                ?? throw new InvalidOperationException("Ollama returned an empty embedding response.");
            if (payload.Embeddings is null || payload.Embeddings.Count != batch.Length ||
                payload.Embeddings.Any(v => v.Count == 0 || v.Any(x => !float.IsFinite(x))))
                throw new InvalidOperationException("Ollama returned invalid embedding vectors.");
            var dimensions = payload.Embeddings[0].Count;
            if (payload.Embeddings.Any(v => v.Count != dimensions))
                throw new InvalidOperationException("Ollama returned inconsistent embedding dimensions.");
            result.AddRange(payload.Embeddings);
        }
        return result;
    }

    private sealed record EmbedResponse([property: JsonPropertyName("embeddings")] List<List<float>>? Embeddings);
}
