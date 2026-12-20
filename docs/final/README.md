# PeerLens academic package

Open **Start.html** locally in a browser for a guided walkthrough of the fictional case. The files work offline. The application link requires the [local preview](../DEPLOYMENT.md).

| File | Contents |
|---|---|
| [Report.html](Report.html) | Twenty-page A4 report with unsigned certificate and declaration, requirements, diagrams, worked score, protocols, charts, references and traceability |
| [Paper.html](Paper.html) | Four-page research manuscript draft |
| [PeerLens.pptx](PeerLens.pptx) | Seventeen editable slides with speaker notes and synthetic browser examples |
| [Defense.html](Defense.html) | Synopsis, five-minute script, 50 viva answers, six interview questions, limitations and résumé text |
| [Evaluation.ipynb](Evaluation.ipynb) | Executed Python notebook for E1–E6 using [aggregate results](metrics.csv) from run 20261219T063035443819Z |
| [Experiment register](../../EXPERIMENTS.md) | Denominators, timing environment, failure analysis and reproduction instructions |

The HTML files are the editable sources. The package uses the project’s existing frontend browser dependency to render the report and paper. Install frontend dependencies first. From the repository root run the following commands in PowerShell.

```powershell
Push-Location frontend
try { npx.cmd playwright install chromium --only-shell } finally { Pop-Location }
node docs/final/print.cjs
```

The script checks for page overflow before writing Report.pdf and Paper.pdf to .local/Phase12. Font metrics vary by machine. The recorded A4 layout used Windows with Arial and Times New Roman. Review headers, footers and pagination after editing.

The student should check institutional wording, register personal contributions and disclose AI assistance as required before signing. No institutional approval, journal acceptance or independent evaluation of reviewer relevance is claimed.

[Installation and environment](../../README.md) · [API](../api/V1.md) · [Data design](../architecture/DATA_MODEL.md) · [Architecture](../../ARCHITECTURE.md) · [Phase 11 methods](../../research/experiments/phase11/README.md)
