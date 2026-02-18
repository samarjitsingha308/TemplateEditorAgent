# TemplateEditorAgent

## Structured Documentation Extraction Utility

`structured_extractor.py` fills a predefined JSON template/schema using only
explicitly stated information from a kickoff meeting summary.

Rules enforced by the utility:
- only explicit mentions are extracted
- missing values become `null`
- schema shape is preserved exactly
- output is valid JSON

## Usage

### 1) Prepare schema template JSON

Example `schema.json`:

```json
{
  "project_name": null,
  "project_owner": null,
  "timeline": {
    "start_date": null,
    "end_date": null
  },
  "risks": null
}
```

### 2) Run extractor with a summary file

```bash
python structured_extractor.py --schema schema.json --summary-file kickoff_summary.txt
```

### 3) Or run extractor with inline summary text

```bash
python structured_extractor.py --schema schema.json --summary "Project Name: Apollo"
```

### Optional pretty JSON

```bash
python structured_extractor.py --schema schema.json --summary-file kickoff_summary.txt --pretty
```

## Web UI

Run a lightweight browser UI:

```bash
python3 structured_extractor_ui.py --host 127.0.0.1 --port 8000
```

Then open:

```text
http://127.0.0.1:8000
```

UI features:
- paste/upload schema template JSON
- paste/upload kickoff summary text
- extract JSON using the strict extraction engine
- copy or download extracted output

## Testing

```bash
python3 -m unittest -v
```