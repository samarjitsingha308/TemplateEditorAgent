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

## Testing

```bash
python -m unittest -v
```