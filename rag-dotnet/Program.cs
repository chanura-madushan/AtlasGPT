using AtlasRag;
using System.Text.Json.Serialization;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddHttpClient<OllamaClient>(client => client.Timeout = TimeSpan.FromMinutes(3));
builder.Services.AddHttpClient<ChromaAdapterClient>(client => client.Timeout = TimeSpan.FromMinutes(15));
builder.Services.AddScoped<DocumentPipeline>();

var app = builder.Build();
var token = Environment.GetEnvironmentVariable("ATLASGPT_INTERNAL_TOKEN");
if (string.IsNullOrWhiteSpace(token))
    throw new InvalidOperationException("ATLASGPT_INTERNAL_TOKEN must be configured.");

app.Use(async (context, next) =>
{
    if (!context.Request.Headers.TryGetValue("X-Atlas-Internal-Token", out var supplied) ||
        !System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(
            System.Text.Encoding.UTF8.GetBytes(supplied.ToString()),
            System.Text.Encoding.UTF8.GetBytes(token)))
    {
        context.Response.StatusCode = StatusCodes.Status401Unauthorized;
        return;
    }
    await next();
});

app.MapGet("/health", () => Results.Ok(new { status = "ok", engine = "dotnet-rag" }));
app.MapPost("/ingest", async (IngestRequest request, DocumentPipeline pipeline, CancellationToken ct) =>
{
    try { return Results.Ok(new { chunks = await pipeline.IngestAsync(request, ct) }); }
    catch (FileNotFoundException ex) { return Results.BadRequest(new { detail = ex.Message }); }
    catch (ArgumentException ex) { return Results.BadRequest(new { detail = ex.Message }); }
});
app.MapPost("/retrieve", async (RetrieveRequest request, DocumentPipeline pipeline, CancellationToken ct) =>
{
    try { return Results.Ok(await pipeline.RetrieveAsync(request, ct)); }
    catch (ArgumentException ex) { return Results.BadRequest(new { detail = ex.Message }); }
});

app.Run("http://127.0.0.1:8090");

public sealed record IngestRequest(string FilePath, int UserId);
public sealed record RetrieveRequest(string Question, int UserId, int NResults = 3, string[]? Source = null);
public sealed record ChunkRecord(string Text, int? Page);
public sealed record RetrievedChunk(
    string Text,
    string Source,
    double Distance,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Page);
