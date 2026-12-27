using DocumentFormat.OpenXml.Packaging;
using UglyToad.PdfPig;
using System.Text.RegularExpressions;

namespace AtlasRag;

public sealed class DocumentPipeline(OllamaClient ollama, ChromaAdapterClient chroma)
{
    private const int ChunkSize = 1000;
    private const int Overlap = 100;

    public async Task<int> IngestAsync(IngestRequest request, CancellationToken ct)
    {
        if (request.UserId <= 0) throw new ArgumentException("user_id must be greater than zero.");
        var path = Path.GetFullPath(request.FilePath);
        if (!File.Exists(path)) throw new FileNotFoundException("Uploaded document was not found.", path);

        var ext = Path.GetExtension(path).ToLowerInvariant();
        List<ChunkRecord> chunks = ext switch
        {
            ".pdf" => LoadPdf(path).SelectMany(p => Split(p.Text).Select(t => new ChunkRecord(t, p.Page))).ToList(),
            ".txt" => Split(await File.ReadAllTextAsync(path, ct)).Select(t => new ChunkRecord(t, null)).ToList(),
            ".docx" => Split(LoadDocx(path)).Select(t => new ChunkRecord(t, null)).ToList(),
            _ => throw new ArgumentException("Unsupported file type. Use PDF, TXT, or DOCX.")
        };
        if (chunks.Count == 0) throw new ArgumentException("The document contains no extractable text.");

        var vectors = await ollama.EmbedAsync(chunks.Select(c => c.Text).ToArray(), ct);
        await chroma.UpsertAsync(chunks, vectors, Path.GetFileName(path), request.UserId, ct);
        return chunks.Count;
    }

    public async Task<IReadOnlyList<RetrievedChunk>> RetrieveAsync(RetrieveRequest request, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request.Question)) throw new ArgumentException("question cannot be blank.");
        if (request.UserId <= 0) throw new ArgumentException("user_id must be greater than zero.");
        if (request.NResults <= 0) throw new ArgumentException("n_results must be greater than zero.");
        var vectors = await ollama.EmbedAsync([request.Question], ct);
        return await chroma.SearchAsync(vectors[0], request.UserId, request.NResults, request.Source ?? [], ct);
    }

    private static List<(int Page, string Text)> LoadPdf(string path)
    {
        using var pdf = PdfDocument.Open(path);
        var pages = new List<(int, string)>();
        foreach (var page in pdf.GetPages())
        {
            var text = page.Text.Trim();
            if (text.Length > 0) pages.Add((page.Number, text));
        }
        return pages;
    }

    private static string LoadDocx(string path)
    {
        using var doc = WordprocessingDocument.Open(path, false);
        return string.Join("\n", doc.MainDocumentPart?.Document.Body?
            .Descendants<DocumentFormat.OpenXml.Wordprocessing.Paragraph>()
            .Select(p => p.InnerText).Where(t => !string.IsNullOrWhiteSpace(t)) ?? []);
    }

    // Sentence-aware paragraph splitting with bounded chunks and overlap.
    private static List<string> Split(string input)
    {
        var output = new List<string>();
        foreach (var paragraph in Regex.Split(input.Trim(), @"\n\s*\n").Where(p => p.Length > 0))
        {
            var sentences = Regex.Split(paragraph.Trim(), @"(?<=[.!?])\s+");
            var current = new List<string>();
            foreach (var sentence in sentences)
            {
                if (sentence.Length > ChunkSize)
                {
                    Flush(current, output); current.Clear();
                    var words = sentence.Split(' ', StringSplitOptions.RemoveEmptyEntries);
                    var piece = "";
                    foreach (var word in words)
                    {
                        if (word.Length > ChunkSize)
                        {
                            if (piece.Length > 0) { output.Add(piece); piece = ""; }
                            for (var i = 0; i < word.Length; i += ChunkSize - Overlap)
                                output.Add(word.Substring(i, Math.Min(ChunkSize, word.Length - i)));
                            continue;
                        }
                        var candidate = piece.Length == 0 ? word : piece + " " + word;
                        if (candidate.Length <= ChunkSize) piece = candidate;
                        else { if (piece.Length > 0) output.Add(piece); piece = word; }
                    }
                    if (piece.Length > 0) output.Add(piece);
                    continue;
                }
                var combined = string.Join(" ", current.Append(sentence));
                if (combined.Length <= ChunkSize) current.Add(sentence);
                else
                {
                    var previous = current.LastOrDefault();
                    Flush(current, output); current.Clear();
                    if (previous is not null && previous.Length + 1 + sentence.Length <= ChunkSize)
                        current.Add(previous);
                    current.Add(sentence);
                }
            }
            Flush(current, output);
        }
        return output;
    }

    private static void Flush(List<string> parts, List<string> output)
    {
        if (parts.Count > 0) output.Add(string.Join(" ", parts));
    }
}

public sealed record RetrievedChunk(string Text, string Source, double Distance, int? Page);
