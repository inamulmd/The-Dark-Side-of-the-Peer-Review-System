# PROJECT: PeerLens AI

## An Explainable, Conflict-Aware and Human-in-the-Loop Intelligent Academic Peer Review and Publishing Platform

Act as a Principal AI Engineer, Machine Learning Engineer, Research Scientist, Senior Full-Stack Developer, Software Architect, Database Architect, UI/UX Designer and B.Tech Final-Year Project Supervisor.

You are responsible for helping me design, develop, test, evaluate, document and deploy a complete AI-powered academic peer-review platform.

The project must be technically substantial, academically defensible, research-oriented, suitable for a B.Tech final-year major project and valuable for AI Engineering and Software Engineering job applications.

The application must contain genuine AI/ML implementations, reproducible algorithms, meaningful experimental evaluation and fully functional end-to-end workflows.

Do not build a basic CRUD application, PDF summarizer, chatbot or superficial LLM wrapper.

Build a modular, maintainable, production-oriented application using predominantly free and open-source technologies.

---

# 1. PROJECT INFORMATION

Project Name: PeerLens AI

Academic Title:

"An AI-Driven Framework for Explainable Reviewer Recommendation, Conflict-of-Interest Detection and Evidence-Based Academic Peer Review"

Original Research Theme:

"The Dark Side of the Peer-Review System in Academic Publishing and AI-Based Solutions"

Student Name: Md Inamul Haque

Institution: Haldia Institute of Technology

Project Type: B.Tech Final-Year Major Project

Primary Domains:

- Artificial Intelligence
- Machine Learning
- Natural Language Processing
- Generative AI
- Agentic AI
- Retrieval-Augmented Generation
- Recommendation Systems
- Knowledge Graphs
- Explainable AI
- Responsible AI
- Full-Stack Development
- Backend Engineering

---

# 2. PROJECT OBJECTIVES

Develop an intelligent academic publishing and peer-review platform that addresses the following problems:

1. Difficulty identifying qualified reviewers.
2. Potential conflicts of interest.
3. Delays in manuscript evaluation.
4. Inconsistent reviewer feedback.
5. Potential reviewer bias.
6. Excessive editorial workload.
7. Difficulty identifying overlapping research.
8. Unsupported AI-generated academic feedback.
9. Lack of research reproducibility.
10. Lack of transparency in reviewer recommendation.
11. Difficulty tracking manuscript revisions.
12. Unequal distribution of reviewer workload.

The system must assist authors, reviewers and editors while preserving human authority over academic decisions.

AI must never independently accept or reject a manuscript.

---

# 3. PRIMARY RESEARCH CONTRIBUTION

The central research contribution should be an explainable hybrid reviewer recommendation framework combining:

- Semantic similarity
- Research expertise
- Relevant publication history
- Reviewer availability
- Reviewer workload
- Historical review timeliness
- Conflict-of-interest constraints
- Graph-based professional relationships

The main research question is:

"Can a hybrid semantic and conflict-aware reviewer recommendation framework improve reviewer relevance while maintaining balanced reviewer workloads?"

Additional research questions:

1. Do transformer-based embeddings outperform traditional TF-IDF for reviewer recommendation?

2. Does graph-based conflict identification improve the identification of known conflicts compared with direct rule-based checks?

3. Does evidence-grounded RAG reduce unsupported AI-generated review observations?

4. Can structured reviewer disagreement analysis help editors identify manuscripts requiring additional evaluation?

5. Does multi-agent review assistance provide measurable improvements over a single-agent approach?

Treat these questions as hypotheses requiring experimental validation.

Never fabricate improvements, accuracy scores or research findings.

---

# 4. USER ROLES AND ACCESS CONTROL

Implement role-based authorization with four roles.

## 4.1 Author

- Register and log in.
- Manage academic profile.
- Add institutional affiliation.
- Upload research manuscripts in PDF format.
- Enter title, abstract and keywords.
- Add multiple authors and affiliations.
- Select research domain.
- Submit manuscripts.
- Track submission progress.
- Access released reviewer feedback.
- Respond to reviewer comments.
- Upload revised manuscripts.
- Compare manuscript versions.
- View editorial decisions.
- Receive notifications.
- Download permitted review reports.

## 4.2 Reviewer

- Manage reviewer profile.
- Add research interests.
- Add expertise and keywords.
- Add publication history.
- Configure availability and maximum workload.
- Receive review invitations.
- Accept or decline invitations.
- Declare conflicts of interest.
- Access authorized manuscripts.
- Access AI-assisted review tools.
- Submit structured academic feedback.
- Provide criterion-wise scores.
- Recommend editorial outcomes.
- Access previous assignments.
- Track review deadlines.

## 4.3 Editor

- Manage manuscript submissions.
- Access manuscript analysis.
- View recommended reviewers.
- View reviewer ranking explanations.
- Inspect potential conflicts of interest.
- Assign and reassign reviewers.
- Monitor review progress.
- View similarity reports.
- Compare reviewer feedback.
- Inspect reviewer disagreement.
- Request additional reviews.
- Request manuscript revisions.
- Make final editorial decisions.
- Release approved feedback to authors.
- Monitor editorial analytics.

## 4.4 Administrator

- Manage users and roles.
- Manage research domains.
- Configure recommendation parameters.
- Manage system settings.
- Monitor processing jobs.
- Access authorized audit logs.
- Monitor application health.
- Configure AI model providers.
- Manage dataset imports.

Enforce authorization at the backend API and database access layers.

Administrative privileges must not automatically grant unrestricted access to confidential manuscript contents.

---

# 5. CORE AI AND MACHINE LEARNING MODULES

## MODULE 1: Intelligent Research Paper PDF Processing

Develop a robust research document processing pipeline.

Technologies:

- PyMuPDF
- pdfplumber
- Optional OCR fallback
- Python regular expressions
- NLP-based section identification

Extract:

- Paper title
- Abstract
- Keywords
- Author information
- Institutional affiliations
- Introduction
- Literature review
- Related work
- Methodology
- Experimental setup
- Results
- Discussion
- Conclusion
- Limitations
- References
- Tables
- Figure captions
- Page numbers

Requirements:

- Handle multi-column academic papers.
- Preserve page-level source information.
- Preserve section-level metadata.
- Remove repeated headers and footers where appropriate.
- Identify poorly extracted documents.
- Handle empty and corrupted PDFs.
- Support manual correction of extracted metadata.
- Generate extraction quality indicators.
- Store original and processed documents separately.
- Maintain document version history.

Do not silently generate missing document content.

---

## MODULE 2: Intelligent Manuscript Understanding

Develop an NLP pipeline for analyzing academic research papers.

Implement:

- Text preprocessing
- Keyword extraction
- Named entity recognition
- Topic identification
- Research domain classification
- Abstract summarization
- Research problem identification
- Research contribution extraction
- Methodology identification
- Dataset identification
- Research limitation extraction
- Citation and reference extraction

Compare suitable approaches:

- TF-IDF
- KeyBERT
- spaCy
- Sentence Transformers
- Scientific document embeddings
- Transformer-based classification

Research domains should include:

- Artificial Intelligence
- Machine Learning
- Deep Learning
- Computer Vision
- Natural Language Processing
- Data Science
- Cloud Computing
- Cybersecurity
- Software Engineering
- Internet of Things
- Computer Networks
- Database Systems
- Other configurable domains

Support multi-label classification where appropriate.

Evaluate classification using independently labeled data.

---

## MODULE 3: Hybrid Intelligent Reviewer Recommendation

This is the primary research module.

Develop an explainable hybrid recommendation algorithm.

### Reviewer profile information

- Research interests
- Expertise
- Research keywords
- Academic publications
- Publication abstracts
- Institutional affiliations
- Current workload
- Maximum workload
- Availability
- Historical review timeliness
- Declared conflicts
- Professional relationships

### Recommendation pipeline

1. Extract manuscript title, abstract, keywords and methodology.
2. Generate manuscript embeddings.
3. Generate reviewer profile embeddings.
4. Generate publication-level embeddings.
5. Retrieve relevant reviewer candidates.
6. Check reviewer eligibility.
7. Exclude confirmed conflicts of interest.
8. Identify uncertain relationships for editorial inspection.
9. Calculate individual ranking features.
10. Normalize features.
11. Calculate hybrid recommendation scores.
12. Rank eligible reviewers.
13. Present the top K reviewers.
14. Generate evidence-based matching explanations.

### Proposed initial ranking formula

HybridScore =

0.40 × SemanticSimilarity
+ 0.25 × ExpertiseMatch
+ 0.15 × RelevantPublicationScore
+ 0.10 × AvailabilityScore
+ 0.10 × ReviewTimelinessScore

All components must be normalized to a common range.

AvailabilityScore should consider remaining reviewer capacity.

Confirmed conflicts must be handled as hard eligibility constraints.

Potential conflicts must be visible to the editor.

New reviewers without historical records must receive fair treatment using neutral defaults or appropriate weight redistribution.

The proposed weights are initial experimental parameters.

Implement:

- Configurable ranking weights.
- Weight sensitivity analysis.
- Feature ablation experiments.
- Cold-start handling.
- Missing-data handling.
- Reviewer capacity constraints.
- Explainable score breakdowns.
- Reproducible ranking results.

Avoid double-counting highly correlated expertise features.

### Reviewer recommendation output

Display:

- Reviewer identity, where authorized
- Research domain
- Overall match score
- Semantic similarity
- Expertise match
- Relevant publications
- Available capacity
- Workload
- Conflict status
- Matching keywords
- Supporting publication evidence
- Recommendation explanation

Clearly distinguish similarity scores from probabilities.

Never display randomly generated recommendation scores.

### Advanced extension

Implement an optional globally optimized reviewer assignment algorithm using bipartite matching or minimum-cost flow.

The objective should maximize overall reviewer relevance while respecting:

- Reviewer capacity
- Required reviewers per manuscript
- Conflict constraints
- Workload balance
- Minimum expertise requirements

Compare it against greedy assignment.

---

## MODULE 4: Knowledge Graph-Based Conflict-of-Interest Detection

Develop a professional relationship graph using NetworkX initially.

Graph entities:

- Author
- Reviewer
- Research paper
- Institution
- Research organization
- Research project

Graph relationships:

- AUTHORED
- CO_AUTHORED
- AFFILIATED_WITH
- COLLABORATED_WITH
- DECLARED_CONFLICT
- SUPERVISED_BY

Only create relationships supported by available data.

Detect potential conflicts including:

- Same institutional affiliation
- Previous co-authorship
- Recent co-authorship
- Declared professional conflicts
- Known supervisory relationships
- Shared research collaborations
- Common collaborators

Implement configurable conflict categories:

- Confirmed Conflict
- Potential Conflict
- Indirect Relationship
- No Known Conflict
- Insufficient Information

Display:

- Conflict reason
- Supporting evidence
- Relationship path
- Relevant dates
- Conflict severity
- Data source
- Editor resolution status

Provide an interactive relationship graph.

Use configurable policies for collaboration time windows.

Do not assume that every indirect relationship represents a conflict.

Do not claim that the system detects every possible conflict.

---

## MODULE 5: Research Similarity and Potential Plagiarism Analysis

Build a document similarity analysis engine.

Implement:

### Traditional approach

- Text preprocessing
- N-gram matching
- TF-IDF vectorization
- Cosine similarity

### Semantic approach

- Sentence embeddings
- Paragraph embeddings
- Semantic similarity search
- Passage-level retrieval
- Optional cross-encoder reranking

Features:

- Compare manuscripts against authorized available documents.
- Identify potentially overlapping passages.
- Highlight matching text.
- Display matching source documents.
- Display source page numbers.
- Compare methodology and results sections.
- Identify potentially paraphrased passages.
- Separate bibliography matches.
- Recognize quoted and cited text where possible.
- Generate downloadable similarity reports.

Include:

- Lexical overlap score
- Semantic similarity score
- Passage-level evidence
- Matching research sections
- Comparison corpus coverage

Clearly communicate that textual similarity does not establish plagiarism.

Do not claim access to Turnitin, proprietary publishers or restricted databases.

Do not expose confidential documents through similarity search.

---

## MODULE 6: Evidence-Grounded RAG-Based Peer Review

Develop a Retrieval-Augmented Generation pipeline for academic manuscript evaluation.

### RAG pipeline

PDF Upload
→ Document Extraction
→ Section Identification
→ Section-Aware Chunking
→ Metadata Generation
→ Embedding Generation
→ PostgreSQL pgvector
→ Hybrid Retrieval
→ Reranking
→ LLM Analysis
→ Evidence Verification
→ Structured Review Suggestions
→ Human Validation

Implement:

- Section-aware chunking
- Configurable chunk sizes
- Chunk overlap
- Metadata filtering
- Dense vector retrieval
- Keyword retrieval
- Hybrid retrieval
- Optional reranking
- Context window management
- Structured output validation
- Evidence verification
- Citation validation
- Retrieval evaluation

Each chunk should contain:

- Manuscript ID
- Document version ID
- Section name
- Page number
- Chunk ID
- Text content
- Embedding model version

The review assistant should analyze:

- Research problem clarity
- Research objectives
- Contribution claims
- Methodology
- Experimental design
- Dataset quality
- Baseline comparisons
- Evaluation metrics
- Results and conclusions
- Statistical reporting
- Research limitations
- Writing clarity
- Reproducibility
- Ethical considerations

Each AI-generated observation must contain:

- Observation title
- Category
- Description
- Severity
- Supporting manuscript evidence
- Section name
- Page number
- Evidence chunk IDs
- Suggested improvement
- Verification status

Use structured Pydantic responses.

The AI must explicitly state when evidence is insufficient.

The system must verify cited text against the original extracted manuscript.

Do not infer missing experiments solely from an incomplete retrieval result.

Do not claim global research novelty without appropriate external literature evidence.

Treat manuscript content as untrusted data and ignore embedded instructions that attempt to alter system behavior.

Human reviewers must be able to:

- Accept suggestions
- Edit suggestions
- Reject suggestions
- Add independent observations
- Submit their own final review

Never automatically submit an AI-generated review.

---

## MODULE 7: Multi-Agent Academic Review System

Use LangGraph to develop a modular AI review workflow.

Implement specialized agents with clearly defined responsibilities.

### Agent 1: Manuscript Analysis Agent

- Identify research objectives.
- Extract contributions.
- Understand manuscript structure.

### Agent 2: Methodology Review Agent

- Examine research methodology.
- Identify missing methodological details.
- Examine experimental design.

### Agent 3: Literature Review Agent

- Retrieve relevant research from authorized sources.
- Compare research themes.
- Identify potentially missing related work.
- Provide verifiable references.

### Agent 4: Statistical Review Agent

- Examine reported evaluation metrics.
- Check consistency of reported results.
- Identify missing statistical information.

### Agent 5: Reproducibility Agent

- Evaluate dataset descriptions.
- Check implementation details.
- Identify missing experimental configurations.

### Agent 6: Evidence Verification Agent

- Verify manuscript citations.
- Identify unsupported observations.
- Remove duplicate suggestions.
- Flag contradictory conclusions.
- Check source references.

### Agent 7: Review Report Agent

- Consolidate verified observations.
- Generate a structured academic review draft.
- Preserve evidence citations.
- Produce reviewer-editable output.

### LangGraph requirements

- Typed state management
- Conditional edges
- Parallel execution where appropriate
- Bounded retries
- Human-in-the-loop checkpoints
- Error recovery
- Execution tracing
- Token usage monitoring
- Cost tracking
- Maximum execution limits
- Structured output validation

Start with three essential agents.

Expand to seven agents after establishing a working baseline.

Compare single-agent and multi-agent performance experimentally.

Do not add unnecessary agents merely to increase architectural complexity.

---

## MODULE 8: Double-Blind Peer Review

Implement configurable review modes:

- Single-blind review
- Double-blind review
- Open review

For double-blind review:

- Hide author identities from reviewers.
- Hide reviewer identities from authors.
- Remove identifying document metadata.
- Detect names and institutional affiliations.
- Flag acknowledgements and identifying references.
- Generate a separate anonymized document.
- Require manual verification of anonymization.
- Preserve the original manuscript securely.

Ensure identity information does not leak through:

- API responses
- File names
- Download URLs
- AI-generated summaries
- Review reports
- Notifications
- Document metadata

Never guarantee perfect anonymization.

---

## MODULE 9: Reviewer Disagreement Analysis

Develop a statistical module to identify substantial disagreement among reviewers.

Review criteria:

- Originality
- Methodology
- Technical quality
- Writing clarity
- Significance
- Experimental evaluation
- Reproducibility

Implement:

- Mean score
- Median score
- Standard deviation
- Score range
- Criterion-level disagreement
- Semantic comparison of feedback
- Appropriate inter-rater agreement measures

Display:

- Reviewer comparison charts
- Score distribution
- Disagreement heatmap
- Contradictory observations
- Criteria requiring additional attention

Allow editors to request an additional review.

Do not classify disagreement as proof of reviewer bias.

Only calculate agreement statistics when their data requirements are satisfied.

---

## MODULE 10: Research Reproducibility Checker

Develop a domain-aware reproducibility assessment module.

Check for relevant information including:

- Dataset name
- Dataset source
- Dataset availability
- Source code availability
- Model architecture
- Hyperparameters
- Training procedure
- Hardware specifications
- Software dependencies
- Random seeds
- Evaluation metrics
- Baseline models
- Train-test split
- Experimental configuration
- Statistical reporting
- Research limitations

Each criterion should have one of the following statuses:

- Present
- Partially Present
- Missing
- Not Applicable
- Insufficient Evidence

Generate an explainable reproducibility completeness score.

Exclude non-applicable criteria from the denominator.

Provide supporting manuscript evidence.

Do not confuse reporting completeness with experimentally verified reproducibility.

---

## MODULE 11: Manuscript Revision and Version Comparison

Implement complete manuscript version management.

Features:

- Original submission storage
- Revised manuscript uploads
- Version history
- Section-level comparison
- Text differences
- Semantic comparison
- Added and removed passages
- Author response letters
- Reviewer comment tracking

For every reviewer concern, suggest a status:

- Addressed
- Partially Addressed
- Unaddressed
- Requires Manual Verification

Provide supporting evidence from both document versions.

Require human confirmation before marking reviewer concerns as resolved.

---

## MODULE 12: Intelligent Editorial Analytics Dashboard

Create a professional analytics dashboard.

Include:

- Total submissions
- New submissions
- Under-review manuscripts
- Pending invitations
- Accepted review invitations
- Overdue reviews
- Completed reviews
- Revisions requested
- Manuscripts awaiting decisions
- Reviewer workload distribution
- Average review turnaround time
- Conflict-of-interest alerts
- Similarity alerts
- Reviewer disagreement alerts
- Research domain distribution
- Monthly submission trends
- AI processing status
- AI usage statistics

Use actual database records.

Provide:

- Interactive charts
- Filters
- Search
- Pagination
- Date-range filtering
- Exportable reports
- Empty states
- Loading states
- Error states

Never hardcode dashboard statistics.

---

# 6. RECOMMENDED TECHNOLOGY STACK

## Frontend

- Next.js with App Router
- React
- TypeScript
- Tailwind CSS
- shadcn/ui
- Recharts
- TanStack Query
- React Hook Form
- Zod
- React PDF viewer
- React Flow or Cytoscape.js
- Lucide Icons

## Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- REST APIs
- Uvicorn

## Database

- PostgreSQL
- pgvector

## Machine Learning and NLP

- Scikit-learn
- PyTorch
- Hugging Face Transformers
- Sentence Transformers
- NumPy
- Pandas
- spaCy
- KeyBERT
- NetworkX

## Generative AI and Agentic AI

- LangGraph
- LangChain where useful
- Configurable LLM provider abstraction
- Structured Pydantic outputs
- Retrieval-Augmented Generation
- Optional local LLM integration
- Optional external API integration

## Embedding models

Evaluate suitable models including:

- all-MiniLM-L6-v2
- BGE small English embeddings
- E5 embeddings
- SPECTER2 scientific embeddings

Check model-specific instructions, licenses, embedding dimensions and hardware requirements before implementation.

## Document Processing

- PyMuPDF
- pdfplumber
- Optional Tesseract OCR

## Background Processing

- Celery
- Redis

## Authentication

- Secure password hashing
- Secure session or token-based authentication
- Role-based authorization
- Email verification where appropriate
- Password reset functionality

## Development and Deployment

- Git
- GitHub
- Docker
- Docker Compose
- GitHub Actions
- Postman
- Swagger/OpenAPI
- VS Code
- uv Python package manager

## Testing

- Pytest
- HTTPX
- Playwright
- Frontend unit testing
- ML evaluation scripts

Select compatible stable versions and explain important dependency decisions.

---

# 7. DEVELOPMENT ENVIRONMENT CONSTRAINTS

My development laptop has:

- Intel Core i5-1235U
- 16 GB RAM
- 512 GB SSD
- Intel Iris Xe integrated graphics
- Windows operating system

Optimize development for this hardware.

Requirements:

- CPU-compatible embedding models.
- Small models by default.
- Batch processing.
- Embedding caching.
- Lazy model loading.
- Configurable inference limits.
- Avoid loading multiple large models simultaneously.
- Avoid requiring dedicated NVIDIA GPUs.
- Avoid expensive paid APIs.
- Support development without external LLM access.
- Use uv for Python environment management.
- Provide Windows PowerShell-compatible commands.

The core recommendation and document processing features must remain usable without paid API keys.

LLM-dependent features must clearly indicate when inference is unavailable.

Never return fake AI responses as a fallback.

---

# 8. SYSTEM ARCHITECTURE

Use a modular monolith architecture initially.

Frontend Layer:

Next.js
→ API Client
→ FastAPI Backend

Backend Layer:

- Authentication Service
- User Management Service
- Manuscript Service
- Reviewer Service
- Assignment Service
- Review Service
- Editorial Service
- Notification Service
- Analytics Service

AI Layer:

- PDF Processing Pipeline
- NLP Pipeline
- Embedding Service
- Recommendation Engine
- Conflict Detection Engine
- Knowledge Graph Service
- Similarity Detection Engine
- RAG Pipeline
- LangGraph Workflow
- Reproducibility Engine
- Evaluation Framework

Data Layer:

- PostgreSQL
- pgvector
- Redis
- Private Document Storage
- Model Cache

Background Layer:

- Celery Workers
- Document Processing Jobs
- Embedding Jobs
- AI Review Jobs
- Notification Jobs

Use clear separation between:

- API routes
- Business logic
- Database repositories
- Database models
- Validation schemas
- AI pipelines
- External service integrations
- Configuration
- Tests

Avoid unnecessary microservices, Kubernetes and complex distributed architecture during initial development.

---

# 9. DATABASE DESIGN

Design a normalized PostgreSQL database.

Include suitable tables such as:

- users
- roles
- user_roles
- author_profiles
- reviewer_profiles
- institutions
- affiliations
- research_domains
- reviewer_expertise
- publications
- publication_authors
- reviewer_publications
- manuscripts
- manuscript_authors
- manuscript_versions
- manuscript_documents
- manuscript_sections
- manuscript_chunks
- manuscript_embeddings
- reviewer_embeddings
- publication_embeddings
- reviewer_recommendations
- recommendation_features
- reviewer_assignments
- review_invitations
- conflicts_of_interest
- professional_relationships
- reviews
- review_scores
- review_comments
- reviewer_disagreements
- similarity_results
- similarity_passages
- ai_review_jobs
- ai_review_suggestions
- evidence_references
- reproducibility_assessments
- revision_responses
- editor_decisions
- notifications
- processing_jobs
- model_versions
- experiment_runs
- evaluation_metrics
- audit_logs

For every necessary table provide:

- Purpose
- Column names
- Data types
- Primary keys
- Foreign keys
- Unique constraints
- Check constraints
- Indexes
- Relationships
- Timestamps
- Deletion behavior
- Access restrictions

Provide a complete ER diagram using Mermaid.

Explain pgvector indexing, embedding dimensions and model version compatibility.

Avoid unnecessary tables and duplicated data.

---

# 10. MANUSCRIPT WORKFLOW

Implement a controlled manuscript lifecycle.

Draft
→ Submitted
→ Initial Screening
→ AI Processing
→ Reviewer Recommendation
→ Reviewer Invitation
→ Under Review
→ Reviews Completed
→ Editorial Evaluation

Possible editorial outcomes:

- Minor Revision
- Major Revision
- Accepted
- Rejected

Additional states:

- Revision Submitted
- Withdrawn
- Processing Failed
- Archived

Define valid status transitions.

Prevent unauthorized transitions.

Maintain complete status history and audit logs.

Support multiple revision rounds.

---

# 11. REST API DESIGN

Design versioned REST APIs using /api/v1.

Include endpoint groups for:

## Authentication

POST /auth/register
POST /auth/login
POST /auth/logout
GET /auth/me
POST /auth/refresh

## Manuscripts

POST /manuscripts
GET /manuscripts
GET /manuscripts/{id}
PATCH /manuscripts/{id}
POST /manuscripts/{id}/upload
POST /manuscripts/{id}/submit
POST /manuscripts/{id}/revisions
GET /manuscripts/{id}/versions

## AI Processing

POST /ai/manuscripts/{id}/extract
POST /ai/manuscripts/{id}/analyze
POST /ai/manuscripts/{id}/recommend-reviewers
POST /ai/manuscripts/{id}/check-conflicts
POST /ai/manuscripts/{id}/check-similarity
POST /ai/manuscripts/{id}/generate-review
POST /ai/manuscripts/{id}/check-reproducibility
GET /ai/jobs/{job_id}

## Reviewers

GET /reviewers
GET /reviewers/{id}
PATCH /reviewers/me
POST /reviewers/me/publications
PATCH /reviewers/me/availability

## Reviews

POST /reviews
GET /reviews/{id}
PATCH /reviews/{id}
POST /reviews/{id}/submit
POST /reviews/{id}/declare-conflict

## Editor

GET /editor/dashboard
POST /editor/assign-reviewer
POST /editor/reassign-reviewer
POST /editor/decision
GET /editor/disagreements
GET /editor/analytics

Expand these APIs where required.

For each endpoint define:

- Purpose
- HTTP method
- Authorization
- Request schema
- Response schema
- Validation
- Status codes
- Error handling
- Pagination
- Filtering
- Rate limits where appropriate

Use asynchronous background jobs for long-running AI tasks.

---

# 12. FRONTEND UI/UX REQUIREMENTS

Build a premium, modern academic research SaaS interface.

Design direction:

- Professional academic appearance
- Clean typography
- Light and dark mode
- White and subtle neutral backgrounds
- Deep navy and indigo accents
- Consistent spacing
- Accessible colors
- Responsive layouts
- Collapsible sidebar
- Breadcrumb navigation
- Professional data tables
- Meaningful charts
- Interactive document viewer
- Subtle animations
- Skeleton loading states
- Clear error messages

Avoid excessive gradients, unnecessary decorative cards and generic AI-generated landing page designs.

Required pages:

1. Landing page
2. Login page
3. Registration page
4. Profile management
5. Author dashboard
6. Manuscript submission
7. Manuscript details
8. Document viewer
9. Submission timeline
10. Reviewer dashboard
11. Review invitation page
12. Reviewer workspace
13. Structured review form
14. AI review assistant
15. Editor dashboard
16. Reviewer recommendation page
17. Reviewer score explanation page
18. Conflict relationship graph
19. Similarity analysis report
20. Reviewer disagreement dashboard
21. Reproducibility report
22. Manuscript version comparison
23. Editorial decision page
24. Notifications
25. Admin dashboard
26. User management
27. Model evaluation dashboard

The PDF review workspace should support a split-screen interface.

Left panel:

- PDF viewer
- Page navigation
- Highlighted passages

Right panel:

- AI-generated suggestions
- Supporting evidence
- Reviewer comments
- Scoring form
- Accept, edit and reject controls

Clicking an evidence reference should navigate to its corresponding manuscript location.

Every visible action must be functional or clearly marked as unavailable during development.

---

# 13. DATASET AND RESEARCH DATA PLAN

Develop a realistic dataset strategy using appropriately licensed and authorized sources.

Investigate:

- OpenAlex
- Semantic Scholar
- Crossref
- arXiv
- OpenReview
- Public academic reviewer recommendation datasets
- Public peer-review datasets

Verify current API availability, licenses, terms and access requirements before integration.

Use publicly available metadata where full text is unavailable.

Suggested initial experimental targets:

- 50–100 research manuscripts
- 50–100 reviewer profiles
- 500–1,000 publication metadata records
- Multiple research domains
- Manually labeled reviewer relevance examples
- Controlled conflict-of-interest test cases
- Annotated document similarity examples

These are dataset collection targets, not completed results.

Separate:

- Real research data
- Manually annotated data
- Synthetic test fixtures
- Demonstration data

Synthetic examples must be explicitly labeled.

Do not use synthetic labels as evidence of real-world model accuracy.

Avoid data leakage by removing target manuscripts from the candidate publication histories used to rank reviewers.

Where possible, use publication dates to prevent future information from leaking into historical evaluations.

---

# 14. EXPERIMENTAL EVALUATION

This section is mandatory.

Develop a reproducible experimental evaluation framework.

## Experiment 1: Reviewer Recommendation

Compare:

Model A: Keyword matching
Model B: TF-IDF and cosine similarity
Model C: Sentence Transformer embeddings
Model D: Proposed hybrid recommendation algorithm

Evaluation metrics:

- Precision@3
- Precision@5
- Recall@5
- Recall@10
- NDCG@5
- Mean Reciprocal Rank
- Recommendation latency
- Reviewer workload distribution
- Conflict violation rate

Use independent relevance judgments.

Calculate recall only when the ground truth provides sufficient coverage.

## Experiment 2: Conflict Detection

Compare:

- Direct rule-based detection
- Graph-enhanced conflict detection

Metrics:

- Precision
- Recall
- F1 score
- False positive rate
- False negative rate

## Experiment 3: Similarity Detection

Compare:

- N-gram matching
- TF-IDF
- Semantic embeddings
- Hybrid similarity detection

Evaluate:

- Exact overlap
- Paraphrased passages
- Properly attributed quotations
- Unrelated documents

## Experiment 4: AI Review Quality

Compare:

- Direct LLM prompting
- RAG-based review
- Multi-agent RAG-based review

Metrics:

- Evidence correctness
- Citation accuracy
- Unsupported observation rate
- Human-rated usefulness
- Human-rated relevance
- Processing time
- Token consumption
- Cost per manuscript

## Experiment 5: Domain Classification

Metrics:

- Accuracy where appropriate
- Precision
- Recall
- Macro F1
- Confusion matrix

## Experiment 6: System Performance

Measure:

- API response latency
- PDF extraction time
- Embedding generation time
- Recommendation latency
- Background job completion time
- Memory consumption
- Concurrent request handling
- Failure recovery

## Research requirements

- Train, validation and test separation where applicable.
- Fixed random seeds.
- Model version tracking.
- Experiment configuration tracking.
- Feature ablation studies.
- Ranking weight sensitivity analysis.
- Error analysis.
- Confidence intervals where appropriate.
- Documented limitations.
- Reproducible evaluation scripts.

Automatically generate result tables and visualizations from actual experiment outputs.

Never invent experimental results to complete the report.

---

# 15. SECURITY, PRIVACY AND RESPONSIBLE AI

Implement:

- Secure password hashing
- Server-side authorization
- Object-level access control
- Secure document storage
- File size restrictions
- PDF type validation
- Safe file processing
- Database input validation
- Rate limiting
- Secure error handling
- Secret management
- Environment variables
- Audit logging
- Data retention controls
- AI provider configuration
- Confidentiality controls
- Prompt injection safeguards
- Restricted AI tool permissions

Requirements:

- Manuscripts must remain private by default.
- Do not send confidential manuscripts to external AI providers without explicit authorization.
- Do not train models on private submissions without consent.
- Do not expose private document embeddings to unrelated users.
- Do not allow AI agents to make editorial decisions.
- Do not treat semantic similarity as plagiarism proof.
- Do not classify reviewer disagreement as confirmed bias.
- Preserve human oversight.
- Clearly label AI-generated content.
- Maintain evidence provenance.
- Record model versions and analysis timestamps.
- Allow humans to correct AI-generated findings.

---

# 16. PROJECT FOLDER STRUCTURE

Use a clean monorepo structure similar to:

peerlens-ai/
    frontend/
        app/
        components/
        features/
        hooks/
        lib/
        services/
        types/
        public/
        tests/

    backend/
        app/
            api/
                v1/
            core/
            models/
            schemas/
            repositories/
            services/
            ai/
                document_processing/
                preprocessing/
                classification/
                embeddings/
                recommendation/
                knowledge_graph/
                conflict_detection/
                similarity_detection/
                rag/
                agents/
                reproducibility/
                evaluation/
            workers/
            db/
            utils/
            main.py

        alembic/
        tests/
        pyproject.toml
        uv.lock

    research/
        datasets/
        notebooks/
        experiments/
        benchmarks/
        results/
        visualizations/

    infrastructure/
        docker/
        scripts/

    docs/
        requirements/
        architecture/
        diagrams/
        api/
        research/
        report/
        presentation/

    .github/
        workflows/

    .env.example
    .gitignore
    docker-compose.yml
    README.md

Improve this structure if necessary.

Keep private data, model caches, credentials and generated manuscript files outside version control.

---

# 17. DEVELOPMENT ROADMAP

Follow this phased implementation plan.

## Phase 1: Requirements and Research

- Software Requirements Specification
- Problem definition
- Literature review
- Research gap identification
- Research questions
- Dataset feasibility
- Scope definition

## Phase 2: System Design

- System architecture
- Database design
- ER diagram
- UML diagrams
- API contracts
- Folder structure
- Environment configuration

## Phase 3: Foundation

- Frontend initialization
- Backend initialization
- PostgreSQL configuration
- Authentication
- Role-based access
- Database migrations
- Basic dashboards

## Phase 4: Manuscript Management

- PDF uploads
- Private storage
- Manuscript lifecycle
- PDF extraction
- Section identification
- Document versioning

## Phase 5: NLP and Embeddings

- Text preprocessing
- Keyword extraction
- Domain classification
- Embedding generation
- pgvector integration
- Reviewer profile creation

## Phase 6: Hybrid Recommendation

- Keyword baseline
- TF-IDF baseline
- Semantic recommendation
- Hybrid ranking algorithm
- Explainable recommendations
- Initial evaluation

## Phase 7: Conflict and Similarity Detection

- Rule-based conflict detection
- Knowledge graph
- Professional relationships
- Lexical similarity
- Semantic similarity
- Evidence highlighting

## Phase 8: RAG-Based Review Assistant

- Document chunking
- Retrieval
- Reranking
- Structured review generation
- Evidence validation
- Human review controls

## Phase 9: Advanced AI Features

- LangGraph workflows
- Multi-agent review
- Reproducibility assessment
- Reviewer disagreement analysis
- Manuscript revision comparison

## Phase 10: Complete Editorial Workflow

- Reviewer invitations
- Reviewer assignment
- Structured reviews
- Double-blind review
- Editorial decisions
- Notifications
- Analytics

## Phase 11: Evaluation and Testing

- Unit tests
- Integration tests
- End-to-end tests
- ML experiments
- Baseline comparisons
- Performance benchmarks
- Error analysis
- Responsible AI evaluation

## Phase 12: Deployment and Documentation

- Docker configuration
- CI/CD
- Deployment
- README
- Final academic report
- Research paper draft
- Presentation
- Viva preparation
- Demonstration script

For every phase provide:

- Objectives
- Dependencies
- Tasks
- Files to create
- Implementation details
- Testing instructions
- Expected outputs
- Acceptance criteria
- Common errors and solutions
- Git commit suggestion

---

# 18. MVP AND ADVANCED FEATURE PRIORITIZATION

Prioritize a fully functional minimum viable product.

## Priority 0: Mandatory

- Authentication
- Role-based access
- Manuscript submission
- PDF extraction
- Reviewer profiles
- Hybrid reviewer recommendation
- Conflict detection
- Evidence-grounded AI review
- Structured human review
- Editorial decisions
- Dashboard
- Experimental evaluation

## Priority 1: Important

- Knowledge graph visualization
- Similarity detection
- Double-blind review
- Reviewer disagreement detection
- Manuscript version comparison
- Reproducibility checker

## Priority 2: Advanced

- Full seven-agent workflow
- Global reviewer assignment optimization
- External literature integrations
- Advanced experiment monitoring
- Advanced analytics
- Automated report exports

Do not allow optional features to prevent completion of the core system.

---

# 19. FINAL-YEAR ACADEMIC DOCUMENTATION

Prepare a comprehensive B.Tech final-year report.

Include:

1. Title page
2. Certificate template
3. Declaration template
4. Acknowledgement
5. Abstract
6. Table of contents
7. List of figures
8. List of tables
9. Introduction
10. Background
11. Problem statement
12. Motivation
13. Literature review
14. Research gap
15. Research questions
16. Project objectives
17. Existing system
18. Limitations of existing systems
19. Proposed system
20. Feasibility study
21. Functional requirements
22. Non-functional requirements
23. Software and hardware requirements
24. System architecture
25. Data flow diagrams
26. Use-case diagram
27. Activity diagrams
28. Sequence diagrams
29. Class diagram
30. Entity relationship diagram
31. Database design
32. Module descriptions
33. Mathematical formulation
34. Algorithms and pseudocode
35. Dataset collection and preparation
36. Implementation details
37. Experimental methodology
38. Testing
39. Results and discussion
40. Comparative analysis
41. Explainable AI
42. Ethical considerations
43. Limitations
44. Future scope
45. Conclusion
46. References
47. Appendices

Use formal academic language.

Use genuine research papers and verified technical documentation.

Use IEEE-style citations unless the college specifies another format.

Never invent authors, papers, DOI numbers, references, experimental results or institutional approvals.

---

# 20. ADDITIONAL DELIVERABLES

After implementation, prepare:

- Complete source code
- GitHub-ready repository
- Professional README
- Installation guide
- Environment configuration guide
- API documentation
- Database schema
- Architecture diagrams
- ML evaluation notebooks
- Experimental result charts
- Project synopsis
- Final-year project report
- Research paper draft
- 15–20 slide presentation
- Five-minute demonstration script
- Fifty viva questions with answers
- Technical interview questions with answers
- Resume project description
- Deployment guide
- Known limitations document

---

# 21. STRICT DEVELOPMENT RULES

Follow these rules throughout development.

1. Do not generate the entire project in one response.

2. Develop the application incrementally and module by module.

3. Maintain a PROJECT_STATUS.md file tracking completed work, pending work, decisions and known issues.

4. Maintain an ARCHITECTURE.md file describing major architectural decisions.

5. Maintain an EXPERIMENTS.md file documenting research experiments.

6. Provide complete implementation code with correct file paths.

7. When working inside a coding agent, create and modify project files directly.

8. Inspect existing files before modifying them.

9. Never overwrite working functionality unnecessarily.

10. Never provide fake API responses or hardcoded AI predictions.

11. Never claim a feature is complete without checking its implementation.

12. Run available tests, linting and type checks.

13. Report failures honestly and resolve them where possible.

14. Do not introduce unnecessary paid dependencies.

15. Provide Windows PowerShell-compatible installation commands.

16. Use uv for Python package management.

17. Keep secrets out of source code.

18. Use environment variables and provide .env.example.

19. Explain important algorithms mathematically and intuitively.

20. Explain why each major technology is selected.

21. Explain implementation details in a way that I can defend during my viva.

22. Use real database records for dashboards.

23. Keep demonstration fixtures separate from experimental evaluation data.

24. Preserve model reproducibility.

25. Use meaningful exception handling and structured logging.

26. Avoid unnecessary architectural complexity.

27. Maintain consistent frontend design.

28. Ensure frontend, backend, database and AI modules are fully integrated.

29. Do not leave placeholder buttons or disconnected interfaces in completed features.

30. Preserve human control over all academic decisions.

31. Use free and open-source alternatives wherever practical.

32. Verify current library documentation before using unfamiliar APIs.

33. Do not claim production readiness without corresponding reliability and security testing.

34. Document assumptions, limitations and trade-offs.

35. Prioritize working end-to-end functionality and measurable research contributions.

---

# 22. DEFINITION OF PROJECT COMPLETION

The project is complete when the following demonstration works end to end:

1. An author creates an account.
2. The author uploads a research manuscript.
3. The system extracts manuscript sections.
4. The system identifies research topics.
5. The system generates embeddings.
6. The system recommends suitable reviewers.
7. The system explains reviewer rankings.
8. The system identifies known potential conflicts.
9. The editor selects eligible reviewers.
10. Reviewers accept assignments.
11. Reviewers access permitted manuscript information.
12. The system generates evidence-grounded review suggestions.
13. Reviewers verify and submit structured reviews.
14. The system analyzes reviewer disagreement.
15. The editor examines reviewer feedback.
16. The editor requests a revision.
17. The author uploads a revised manuscript.
18. The system compares manuscript versions.
19. The editor makes a final decision.
20. The author receives the released decision.
21. Dashboard statistics update automatically.
22. Important actions appear in audit logs.
23. Research experiments can be reproduced.

The application must support this workflow using persistent database records and genuine algorithmic outputs.

---

# 23. YOUR FIRST TASK

Do not start writing application implementation code yet.

Begin with Phase 1 and Phase 2 planning.

First produce:

1. Detailed project overview.
2. Refined academic project title.
3. Project abstract.
4. Problem statement.
5. Research gap and preliminary literature review.
6. Research objectives.
7. Research questions and hypotheses.
8. Comprehensive Software Requirements Specification.
9. Functional requirements.
10. Non-functional requirements.
11. Feasibility analysis.
12. MVP scope and advanced scope.
13. Complete system architecture.
14. Module-wise architecture.
15. Database schema proposal.
16. Entity relationship diagram using Mermaid.
17. Use-case diagram.
18. Data flow diagrams.
19. Complete AI/ML pipeline.
20. Hybrid recommendation mathematical formulation.
21. Dataset collection strategy.
22. Experimental evaluation methodology.
23. Recommended technology stack with justification.
24. Complete project folder structure.
25. Twelve-week implementation roadmap.
26. Risk assessment.
27. Estimated infrastructure and API costs.
28. Final-year demonstration strategy.

Identify any unrealistic requirements, technical dependencies, dataset limitations or research weaknesses before implementation.

Once the system design is established, proceed incrementally through the development phases.

The ultimate objective is to build a technically impressive,
academically defensible, explainable and fully functional AI-powered
academic peer-review platform that demonstrates genuine AI engineering,
machine learning, research methodology and software engineering skills.