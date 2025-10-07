---
search:
  boost: 1
---

# Running Pattern Insight Service Blueprint

Design a LangGraph-powered service that ingests running activity data and returns personalized insights about a runner's health, style, personality cues, and preferred locations.

## Product goals

- **Holistic insights** – Summarize cardio health trends, classify runner type (e.g., speed-focused vs. endurance), infer personality traits from behavior, and spotlight habitual running zones.
- **Actionability** – Translate analytics into coaching tips, alerts, or recommended workouts.
- **Privacy-first** – Let runners control data retention, anonymize geo traces, and honor consent.
- **Scalable experimentation** – Quickly test new metrics or narrative formats without rebuilding infrastructure.

## Data foundation

| Input | Examples | Processing notes |
|-------|----------|------------------|
| Wearable metrics | Pace, cadence, heart rate, VO₂ max, recovery time | Normalize to per-session aggregates; compute Z-scores vs. personal baselines. |
| GPS traces | GeoJSON polylines, timestamps | Map-match to known routes, cluster areas of interest, remove sensitive locations. |
| Contextual metadata | Weather, surface type, shoe rotation, mood tags | Join on timestamps; impute missing values with rolling averages. |
| Survey signals | Self-reported goals, injuries, personality quizzes | Use to prime LLM prompts and personalize risk thresholds. |

### Feature engineering highlights

- Time-series trends: rolling averages, HRV stability indices, fatigue scores (acute:chronic workload ratio).
- Behavioral signatures: negative split frequency, cadence variability, sprint interval adherence.
- Geospatial clusters: DBSCAN or HDBSCAN clusters on GPS coordinates to name "home trail", "hill repeats", etc.
- Social/context: correlation of performance with weather, time-of-day, or group runs.

## System architecture

```mermaid
graph TD
    A[Data ingestion workers] --> B[Feature store]
    B --> C[Analytics jobs]
    C --> D[LangGraph workflow]
    D --> E{Insight generator}
    E --> F[Health dashboard]
    E --> G[Coach alerts]
    E --> H[API/SDK consumers]
    subgraph LangGraph runtime
        D
        E
    end
```

1. **Data ingestion** – Scheduled jobs pull workouts from wearables (Strava, Garmin, Apple Health) using OAuth tokens, append to a lake house table, and enqueue feature updates.
2. **Feature store** – Materialize per-run and aggregate metrics in DuckDB, Snowflake, or a vector database for similarity queries.
3. **Analytics jobs** – Batch classifiers score health risk, runner archetype, burnout probability, and geographic hotspots.
4. **LangGraph workflow** – Orchestrates tool calls to fetch features, run LLM evaluations, and compile personalized narratives.
5. **Delivery** – Expose streaming responses to a mobile app, push notifications to coaches, and exports for partners.

## LangGraph workflow design

Create a graph with specialized nodes:

| Node | Purpose | Implementation notes |
|------|---------|-----------------------|
| `fetch_profile` | Load latest metrics and user preferences. | Call vector store and relational tables; ensure PII masking. |
| `health_scoring` | Apply rule-based and ML health classifiers. | Use Python function node with on-call cardiology heuristics and gradient boosting model outputs. |
| `runner_archetype` | Label runner type (sprinter, tempo-focused, endurance) | Combine clustering scores with rules; store confidence interval. |
| `persona_inference` | Draft personality narrative. | Prompt LLM with behavior summaries; constrain tone, include caveats. |
| `geo_hotspots` | Summarize frequent routes/regions. | Use geospatial toolkit (e.g., GeoPandas) to name clusters; mask home coordinates. |
| `insight_assembler` | Merge structured outputs into message plan. | Build JSON plan consumed by final LLM.
| `narrative_llm` | Generate final response. | Provide rubric, include disclaimers, and cite metrics. |
| `feedback_loop` | Capture user reactions and coach edits. | Append to memory channel for reinforcement and evaluation. |

### Sample graph skeleton (Python)

```python
from langgraph.graph import Graph
from langgraph.checkpoint.memory import MemorySaver

workflow = Graph()
workflow.add_node("fetch_profile", fetch_profile)
workflow.add_node("health_scoring", health_scoring)
workflow.add_node("runner_archetype", runner_archetype)
workflow.add_node("persona_inference", persona_inference)
workflow.add_node("geo_hotspots", geo_hotspots)
workflow.add_node("insight_assembler", insight_assembler)
workflow.add_node("narrative_llm", narrative_llm)
workflow.add_node("feedback_loop", feedback_loop)

workflow.set_entry_point("fetch_profile")
workflow.add_edge("fetch_profile", "health_scoring")
workflow.add_edge("health_scoring", "runner_archetype")
workflow.add_edge("runner_archetype", "persona_inference")
workflow.add_edge("persona_inference", "geo_hotspots")
workflow.add_edge("geo_hotspots", "insight_assembler")
workflow.add_edge("insight_assembler", "narrative_llm")
workflow.add_edge("narrative_llm", "feedback_loop")
workflow.add_edge("feedback_loop", "fetch_profile")

app = workflow.compile(checkpointer=MemorySaver())
```

Use conditional edges to skip nodes when data is missing (e.g., skip `geo_hotspots` if no GPS) and add branch logic to escalate health risks.

## Insight templates

- **Health status** – `"Cardio load is trending {{trend_direction}} with resting HR change of {{delta}} bpm."`
- **Runner type** – Weighted mix of cluster label, training volume, and cadence signature.
- **Personality cues** – Use Big Five-aligned adjectives but emphasize probabilistic nature: "Patterns hint at high conscientiousness due to consistent tempo runs.".
- **Activity regions** – Provide generalized area names ("Han River Park", "Namsan Trail"), not raw coordinates.

## Feedback and learning loops

- Collect thumbs-up/down or text edits on each insight component; store structured feedback events.
- Use LangSmith or custom evaluation jobs to compare generated insights against coach annotations.
- Retrain archetype classifier monthly using updated labeled sessions.
- Track drift in heart-rate metrics to adjust personalized baselines.

## Privacy, compliance, and trust

- Implement opt-in toggles for sharing GPS and biometrics; default to minimal retention.
- Hash device identifiers; separate encryption keys for health vs. behavioral data.
- Provide in-product disclaimers and links to professional care; escalate red flags to telehealth partners only with consent.
- Maintain audit logs for model prompts and responses for regulatory review.

## Rollout roadmap

1. **MVP (4–6 weeks)** – Health + runner type insights, manual data upload, static narratives.
2. **Beta (6–12 weeks)** – Automated wearable sync, geo hotspots, personality drafts, mobile push delivery.
3. **General availability** – Adaptive coaching loops, real-time streaming, bilingual narratives (Korean/English), partner integrations.

## Success metrics

- Weekly active runners receiving insights.
- Average feedback score per insight component.
- Reduction in injury incidents among monitored runners.
- Time-to-alert from anomaly detection to user notification.

By layering structured analytics with LangGraph-controlled LLM generation, the service can deliver trustworthy, explainable running insights while keeping iteration cycles fast.
