# AGENT.md
## AI Business Assistant Widget Platform

This document provides COMPLETE project context for AI coding agents working on this repository.

The goal is to ensure any coding agent understands:
- product vision
- business goals
- architecture decisions
- coding standards
- system constraints
- future roadmap

Agents MUST read this file before making architectural or implementation decisions.

---

# 1. PRODUCT OVERVIEW

## Product Name (Working)
AI Business Assistant Widget

## Product Type
SaaS Platform

## Core Idea
A plug-and-play AI chat widget that businesses embed into their websites to automate:

- customer support
- lead generation
- sales assistance
- workflow automation
- customer engagement

This is NOT just a chatbot.

It is an **AI Agent capable of performing business actions**.

---

## Primary Value Proposition

Businesses install one script:

<script src="https://widget.domain.com/sdk.js"></script>

And instantly get:

- AI support agent
- AI sales assistant
- AI knowledge assistant
- automated lead capture
- business workflow execution

---

# 2. TARGET USERS

Primary:
- Ecommerce stores (WooCommerce / Shopify)
- SaaS companies
- Agencies
- Service businesses

Secondary:
- startups
- local businesses

NOT targeting enterprise initially.

---

# 3. CORE PROBLEMS WE SOLVE

1. Repetitive customer questions
2. Lost leads outside business hours
3. Slow support response time
4. Fragmented knowledge bases
5. Manual lead qualification
6. Lack of automation on websites

---

# 4. HIGH LEVEL SYSTEM ARCHITECTURE
Website Visitor
↓
Embeddable Widget (JS SDK)
↓
Realtime Chat Gateway
↓
Conversation Service
↓
AI Agent Engine
↓
Knowledge + Memory Layer
↓
Business Integrations


---

# 5. SYSTEM COMPONENTS

## 5.1 Widget SDK (Frontend)

Responsibilities:
- floating chat UI
- realtime messaging
- session identification
- branding customization
- page context awareness

Requirements:
- lightweight
- async loading
- iframe or shadow DOM isolation
- mobile responsive

---

## 5.2 Chat Gateway

Handles:
- websocket/SSE connections
- message streaming
- authentication
- rate limiting

Stateless service.

---

## 5.3 Conversation Service

Responsible for:
- storing messages
- session tracking
- token counting
- conversation retrieval

---

## 5.4 AI Agent Engine (CORE SYSTEM)

This is the brain.

Responsibilities:
- LLM calls
- tool calling
- context building
- RAG retrieval
- decision making

Agent decides:
- answer
- ask question
- capture lead
- execute action
- escalate to human

---

## 5.5 Knowledge System (RAG)

Sources:
- website crawl
- uploaded PDFs
- FAQs
- documentation
- product catalogs

Pipeline:
1. ingest content
2. chunk text
3. generate embeddings
4. store vectors
5. semantic retrieval

---

## 5.6 Business Integration Layer

Examples:
- CRM
- email
- Slack
- order systems
- booking APIs

Agent can execute actions via tools.

---

# 6. DATABASE ARCHITECTURE

Hybrid model REQUIRED.

## PostgreSQL (Primary DB)

Tables:

users
organizations
projects
chat_sessions
messages
leads
knowledge_documents
agent_configs

Messages schema:

id
session_id
role (user|assistant|system)
content
token_count
created_at
metadata(jsonb)

---

## Vector Storage (pgvector)

Stores:
- embeddings
- semantic memory
- knowledge chunks

---

## Redis

Used for:
- active sessions
- caching
- rate limiting
- streaming state
- temporary memory

---

# 7. AI AGENT BEHAVIOR MODEL

Agent operates using loop:

1. Receive user message
2. Load session memory
3. Retrieve knowledge (RAG)
4. Evaluate intent
5. Decide action

Possible actions:
- respond normally
- ask clarification
- capture lead
- call tool
- escalate to human

Agent must prioritize:
HELPFULNESS > SALES > DATA COLLECTION

---

# 8. CORE FEATURES (MVP)

## MUST IMPLEMENT

### Chat Widget
- embeddable script
- realtime chat

### Knowledge Training
- URL ingestion
- file upload
- auto embedding

### Lead Capture
Agent collects:
- name
- email
- phone (optional)

### Memory
- session memory
- returning visitor recognition

### Human Handoff
- notify operator
- pause AI

---

# 9. DIFFERENTIATING FEATURES (PHASE 2)

- AI actions (tool execution)
- order lookup
- appointment booking
- multi-channel inbox
- analytics dashboard
- auto website understanding

---

# 10. FUTURE VISION (IMPORTANT)

The platform evolves from:

Chatbot → AI Assistant → AI Employee → Autonomous Business Agent

Future capabilities:
- workflow automation
- proactive engagement
- revenue optimization
- multi-agent collaboration

Agents should design extensible systems.

---

# 11. CODING PRINCIPLES

## Architecture
- modular services
- event-driven design
- stateless APIs
- queue-based async tasks

## Backend
- Node.js services preferred
- REST + streaming endpoints
- background workers for AI tasks

## Database
- normalized relational schema
- JSONB for flexible metadata
- avoid premature microservices

---

## Performance Rules

- Never block request with LLM calls
- Use queues for heavy processing
- Stream responses whenever possible
- Cache embeddings lookups

---

## AI Rules

DO NOT:
- send entire chat history blindly
- exceed token budgets
- store raw prompts without structure

ALWAYS:
- summarize long history
- retrieve relevant context only
- log tool decisions

---

# 12. SECURITY REQUIREMENTS

- tenant isolation mandatory
- API keys encrypted
- no cross-organization data leakage
- sanitize uploaded documents
- rate limit widget usage

---

# 13. OBSERVABILITY

Must include:
- conversation logs
- AI latency tracking
- token usage metrics
- error monitoring
- tool execution logs

---

# 14. MONETIZATION MODEL

Usage-based SaaS:

Plans based on:
- conversations
- AI tokens
- active agents
- integrations

Agent implementations must allow usage tracking.

---

# 15. NON-GOALS (IMPORTANT)

Do NOT build:
- generic chatbot builder
- enterprise complexity initially
- custom LLM training
- on-device models

Focus:
FAST DEPLOYMENT + BUSINESS VALUE.

---

# 16. DEVELOPMENT PRIORITY ORDER

1. chat infrastructure
2. message persistence
3. AI responses
4. knowledge ingestion
5. lead capture
6. analytics
7. integrations
8. automation tools

---

# 17. SUCCESS METRICS

Primary KPIs:
- leads captured
- conversations resolved by AI
- response latency
- conversion uplift
- retention rate

---

# 18. GUIDELINES FOR AI CODING AGENTS

Before implementing ANY feature:

1. Verify alignment with product vision.
2. Prefer extensible solutions.
3. Avoid tight coupling to one LLM provider.
4. Design for multi-tenant SaaS.
5. Optimize for cost efficiency.

If unsure:
Choose scalability + simplicity over complexity.

---

# END OF AGENT CONTEXT