"""Platform models: workspaces, providers/models, knowledge bases, RAG,
agents, evaluations, traces, workflows.

Additive only: existing farmer tables are untouched. Every platform resource
carries ``workspace_id`` and routers filter on it (workspace isolation).
Embeddings are stored canonically as JSON (portable SQLite/Postgres) and,
on Postgres, mirrored into a pgvector column via a variant type.
"""

from __future__ import annotations

import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)

from .db_models import Base

SYSTEM_WORKSPACE_ID = "system-workspace"


def _uuid() -> str:
    return str(uuid.uuid4())


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    settings = Column(JSON, nullable=True, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_ws_member"),)

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String, nullable=False, default="editor")  # owner|editor|viewer
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ProviderConnection(Base):
    __tablename__ = "provider_connections"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    provider_type = Column(String, nullable=False, index=True)
    base_url = Column(String, nullable=True)
    encrypted_api_key = Column(Text, nullable=True)  # Fernet ciphertext only, never plaintext
    api_key_hint = Column(String, nullable=True)  # last4 hint for UI, not the secret
    is_enabled = Column(Boolean, nullable=False, default=True)
    is_default = Column(Boolean, nullable=False, default=False)
    last_test_status = Column(String, nullable=True)  # ok|failed|untested
    last_test_message = Column(String, nullable=True)
    last_test_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ModelConfiguration(Base):
    __tablename__ = "model_configurations"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    provider_connection_id = Column(String, ForeignKey("provider_connections.id"), nullable=True, index=True)
    provider_type = Column(String, nullable=True)  # denormalized preset e.g. openai_compatible, local
    display_name = Column(String, nullable=False)
    model_id = Column(String, nullable=False)  # exact identifier sent to the provider
    role = Column(String, nullable=False, default="chat", index=True)  # chat|embedding|rerank|vision|audio
    capabilities = Column(JSON, nullable=True, default=list)  # e.g. ["chat","vision","streaming"]
    context_limit = Column(Integer, nullable=True)
    max_output_tokens = Column(Integer, nullable=True)
    temperature = Column(Float, nullable=True)
    embedding_dim = Column(Integer, nullable=True)
    input_price_per_1m = Column(Float, nullable=True)  # user-supplied pricing; null = unknown, never guessed
    output_price_per_1m = Column(Float, nullable=True)
    is_default = Column(Boolean, nullable=False, default=False)
    is_enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (Index("ix_model_ws_role", "workspace_id", "role"),)


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True, default=list)
    embedding_model_config_id = Column(String, ForeignKey("model_configurations.id"), nullable=True)
    embedding_model_id = Column(String, nullable=True)  # snapshot for display/audit
    embedding_dim = Column(Integer, nullable=True)
    chunking_config = Column(JSON, nullable=True, default=dict)
    is_archived = Column(Boolean, nullable=False, default=False)
    is_system = Column(Boolean, nullable=False, default=False)
    # --- Agricultural knowledge metadata (knowledge spine) -------------------
    # Curators tag what a collection covers and where its authority comes from
    # so the farmer surface can be honest about provenance and can filter by
    # crop/region/season later without re-ingesting anything.
    crop_tags = Column(JSON, nullable=True, default=list)  # e.g. ["rice", "potato"]
    region = Column(String, nullable=True)  # e.g. "Bangladesh", "Rangpur"
    season = Column(String, nullable=True)  # e.g. "Kharif-II", "Rabi"
    source_authority = Column(String, nullable=True)  # e.g. "DAE", "BARI", "Expert reviewer"
    # community | expert | verified | official. Shown to farmers next to a
    # citation; never silently upgraded.
    trust_level = Column(String, nullable=False, default="community", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    knowledge_base_id = Column(String, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    filename = Column(String, nullable=True)
    source_type = Column(String, nullable=False, default="upload")  # upload|url|seed
    source_url = Column(String, nullable=True)
    mime_type = Column(String, nullable=True)
    size_bytes = Column(Integer, nullable=True)
    checksum = Column(String, nullable=True, index=True)  # sha256 of current version bytes/text
    status = Column(String, nullable=False, default="pending", index=True)  # pending|processing|ready|failed
    error = Column(Text, nullable=True)
    current_version = Column(Integer, nullable=False, default=1)
    doc_metadata = Column(JSON, nullable=True, default=dict)
    # Review workflow: published is the default so existing corpora keep being
    # retrievable; rejected documents are excluded from farmer retrieval.
    review_status = Column(String, nullable=False, default="published", index=True)  # draft|in_review|published|rejected
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("document_id", "version", name="uq_doc_version"),)

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, nullable=False, index=True)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    storage_path = Column(String, nullable=True)
    checksum = Column(String, nullable=True)
    size_bytes = Column(Integer, nullable=True)
    mime_type = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    knowledge_base_id = Column(String, nullable=True, index=True)
    document_id = Column(String, nullable=True, index=True)
    job_type = Column(String, nullable=False, default="ingest", index=True)  # ingest|reembed|evaluate|workflow
    status = Column(String, nullable=False, default="pending", index=True)  # pending|running|completed|failed
    stage = Column(String, nullable=True)
    progress = Column(Integer, nullable=False, default=0)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=3)
    error = Column(Text, nullable=True)
    result = Column(JSON, nullable=True)
    payload = Column(JSON, nullable=True, default=dict)
    idempotency_key = Column(String, nullable=True, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    knowledge_base_id = Column(String, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    document_id = Column(String, ForeignKey("documents.id"), nullable=False, index=True)
    document_version = Column(Integer, nullable=False, default=1)
    chunk_index = Column(Integer, nullable=False, default=0)
    text = Column(Text, nullable=False)
    search_text = Column(Text, nullable=True)  # lowercased text for BM25/keyword scoring
    chunk_metadata = Column(JSON, nullable=True, default=dict)
    embedding_json = Column(JSON, nullable=True)  # canonical embedding (true dimension), both dialects
    # Postgres deployments additionally get a raw-SQL ``embedding_vector``
    # vector(3072) mirror column from migration 0015 (zero-padded copy);
    # it is intentionally not mapped here so SQLite create_all stays portable.
    embedding_dim = Column(Integer, nullable=True)
    embedding_model = Column(String, nullable=True)
    token_count = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_chunk_ws_kb_doc", "workspace_id", "knowledge_base_id", "document_id"),)


class RAGConfiguration(Base):
    __tablename__ = "rag_configurations"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    knowledge_base_ids = Column(JSON, nullable=True, default=list)
    chat_model_config_id = Column(String, nullable=True)
    embedding_model_config_id = Column(String, nullable=True)
    reranker_model_config_id = Column(String, nullable=True)
    retrieval_method = Column(String, nullable=False, default="hybrid")  # dense|bm25|hybrid|keyword
    top_k = Column(Integer, nullable=False, default=5)
    similarity_threshold = Column(Float, nullable=True)
    system_prompt = Column(Text, nullable=True)
    temperature = Column(Float, nullable=True, default=0.2)
    max_tokens = Column(Integer, nullable=True, default=1024)
    query_rewriting = Column(Boolean, nullable=False, default=False)
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PlaygroundConversation(Base):
    __tablename__ = "playground_conversations"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    agent_id = Column(String, nullable=True, index=True)
    rag_config_id = Column(String, nullable=True)
    title = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PlaygroundMessage(Base):
    __tablename__ = "playground_messages"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, nullable=False, index=True)
    conversation_id = Column(String, ForeignKey("playground_conversations.id"), nullable=False, index=True)
    role = Column(String, nullable=False)  # user|assistant|system
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=True)  # citations actually returned to the client
    trace_id = Column(String, nullable=True, index=True)
    model_snapshot = Column(JSON, nullable=True)
    token_usage = Column(JSON, nullable=True)
    latency_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AITrace(Base):
    __tablename__ = "ai_traces"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, nullable=False, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    conversation_id = Column(String, nullable=True, index=True)
    agent_id = Column(String, nullable=True)
    operation = Column(String, nullable=False, default="chat", index=True)  # chat|compare|retrieve|agent|workflow|evaluation
    provider_type = Column(String, nullable=True)
    model_id = Column(String, nullable=True)
    knowledge_base_ids = Column(JSON, nullable=True, default=list)
    query = Column(Text, nullable=True)  # truncated by retention-conscious callers
    stages = Column(JSON, nullable=True, default=list)  # [{name,duration_ms,status,detail}]
    retrieved = Column(JSON, nullable=True)  # chunk ids + scores actually used
    token_usage = Column(JSON, nullable=True)  # null unless provider reported usage
    latency_ms = Column(Float, nullable=True)
    status = Column(String, nullable=False, default="ok", index=True)  # ok|failed
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, nullable=True, index=True)
    actor_user_id = Column(Integer, nullable=True, index=True)
    action = Column(String, nullable=False, index=True)
    resource_type = Column(String, nullable=True)
    resource_id = Column(String, nullable=True)
    detail = Column(JSON, nullable=True, default=dict)  # never contains secrets
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    system_prompt = Column(Text, nullable=True)
    provider_connection_id = Column(String, nullable=True)
    model_config_id = Column(String, nullable=True)  # chat (or vision) model override
    knowledge_base_ids = Column(JSON, nullable=True, default=list)
    tool_names = Column(JSON, nullable=True, default=list)  # allowlist from the real tool registry
    language = Column(String, nullable=True, default="en")
    temperature = Column(Float, nullable=True)
    max_tokens = Column(Integer, nullable=True)
    is_enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class EvaluationDataset(Base):
    __tablename__ = "evaluation_datasets"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class EvaluationItem(Base):
    __tablename__ = "evaluation_items"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, nullable=False, index=True)
    dataset_id = Column(String, ForeignKey("evaluation_datasets.id"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    reference_answer = Column(Text, nullable=True)
    expected_document_ids = Column(JSON, nullable=True, default=list)
    expected_chunk_ids = Column(JSON, nullable=True, default=list)
    item_metadata = Column(JSON, nullable=True, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    dataset_id = Column(String, ForeignKey("evaluation_datasets.id"), nullable=False, index=True)
    rag_config_id = Column(String, nullable=True)
    model_config_id = Column(String, nullable=True)
    status = Column(String, nullable=False, default="pending", index=True)
    metrics = Column(JSON, nullable=True)
    results = Column(JSON, nullable=True)  # per-item detail incl. measured latency/tokens
    config_snapshot = Column(JSON, nullable=True, default=dict)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    finished_at = Column(DateTime(timezone=True), nullable=True)


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    graph = Column(JSON, nullable=True, default=dict)  # {"nodes":[...],"edges":[...]}
    is_enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=False, index=True)
    workflow_id = Column(String, ForeignKey("workflows.id"), nullable=False, index=True)
    status = Column(String, nullable=False, default="pending", index=True)  # pending|running|completed|failed
    inputs = Column(JSON, nullable=True, default=dict)
    node_results = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class FarmerFeedback(Base):
    """Farmer rating of one assistant answer, closing the knowledge loop.

    A thumbs-down is a signal for curators: it stores the exact question,
    answer, reason and the cited chunks so a reviewer can open the source
    documents, fix the corpus, and mark the item resolved. No PII beyond the
    authenticated user id is stored.
    """

    __tablename__ = "farmer_feedback"

    id = Column(String, primary_key=True, default=_uuid)
    workspace_id = Column(String, ForeignKey("workspaces.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    conversation_id = Column(Integer, nullable=True)
    query = Column(Text, nullable=False)
    answer = Column(Text, nullable=True)
    rating = Column(String, nullable=False, index=True)  # up|down
    reason = Column(String, nullable=True)  # wrong|unsafe|unclear|not_local|helpful|other
    comment = Column(Text, nullable=True)
    sources = Column(JSON, nullable=True, default=list)  # [{chunk_id, title, score}]
    status = Column(String, nullable=False, default="open", index=True)  # open|resolved
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)
