from __future__ import annotations

import json
from typing import Any

import boto3

from app import config


def extract_graph(chunks: list[dict[str, Any]], row) -> dict[str, Any]:
    if not config.BEDROCK_GRAPH_EXTRACTION_MODEL_ID:
        return {"entities": [], "relationships": []}
    client = boto3.client("bedrock-runtime", region_name=config.AWS_REGION)
    accepted_entities = {"Product", "Integration", "Feature", "Plan", "Policy", "API", "Entity"}
    accepted_relationships = {"SUPPORTS", "REQUIRES", "AVAILABLE_IN", "INCLUDES", "DEPENDS_ON", "REPLACES", "RELATED_TO"}
    entities = []
    relationships = []
    for chunk in chunks:
        prompt = (
            "Extract only supported entities and relationships as JSON. "
            f"Entity types: {sorted(accepted_entities)}. "
            f"Relationship types: {sorted(accepted_relationships)}. "
            "Return keys entities and relationships. "
            f"Source text:\n{chunk['content'][:8000]}"
        )
        response = client.invoke_model(
            modelId=config.BEDROCK_GRAPH_EXTRACTION_MODEL_ID,
            body=json.dumps({"anthropic_version": "bedrock-2023-05-31", "max_tokens": 2048, "messages": [{"role": "user", "content": prompt}]}),
            accept="application/json",
            contentType="application/json",
        )
        payload = json.loads(response["body"].read())
        content = payload.get("content", [])
        data = json.loads(content[0]["text"]) if content else {}
        for entity in data.get("entities", []):
            if entity.get("type") in accepted_entities:
                entities.append({"name": str(entity["name"]).strip(), "type": entity["type"]})
        for relationship in data.get("relationships", []):
            if relationship.get("relation") in accepted_relationships:
                confidence = float(relationship.get("confidence", 0))
                if confidence >= 0.5:
                    relationships.append({
                        **relationship,
                        "confidence": confidence,
                        "chunk_id": chunk["chunk_id"],
                        "tenant_id": str(row["organization_id"]),
                        "agent_id": str(row["agent_id"]),
                    })
    return {"entities": entities, "relationships": relationships}


def neptune_upsert(graph: dict[str, Any], row) -> None:
    if not config.NEPTUNE_ENDPOINT:
        return
    import requests
    from botocore.awsrequest import AWSRequest
    from botocore.auth import SigV4Auth
    import boto3

    endpoint = config.NEPTUNE_ENDPOINT.rstrip("/")
    credentials = boto3.Session().get_credentials()
    tenant_id = str(row["organization_id"])
    agent_id = str(row["agent_id"])
    document_id = str(row["document_id"])
    version_id = str(row["id"])

    statements = []
    parameters = []
    for entity in graph["entities"]:
        normalized = " ".join(entity["name"].lower().split())
        stable_id = f"{tenant_id}:{agent_id}:{normalized}"
        statements.append(
            "MERGE (e:Entity {stableId: $stableId}) "
            "SET e.tenantId = $tenantId, e.agentId = $agentId, "
            "e.normalizedName = $normalized, e.displayName = $displayName "
            "SET e:" + entity["type"] 
        )
        parameters.append({
            "query": statements[-1].replace("{label}", entity["type"]),
            "parameters": {
                "stableId": stable_id, "tenantId": tenant_id, "agentId": agent_id,
                "normalized": normalized, "displayName": entity["name"],
            },
        })
    for relationship in graph["relationships"]:
        source = " ".join(relationship["source"].lower().split())
        target = " ".join(relationship["target"].lower().split())
        relation = relationship["relation"]
        statements = [
            "MATCH (source:Entity {tenantId: $tenantId, agentId: $agentId, normalizedName: $source})",
            "MATCH (target:Entity {tenantId: $tenantId, agentId: $agentId, normalizedName: $target})",
            f"MERGE (source)-[r:{relation}]->(target)",
            "SET r.tenantId = $tenantId, r.agentId = $agentId, r.documentId = $documentId, "
            "r.documentVersionId = $versionId, r.chunkId = $chunkId, r.confidence = $confidence, "
            "r.extractionMethod = $model, r.validationStatus = 'validated'",
        ]
        params = {
            "tenantId": tenant_id, "agentId": agent_id, "source": source, "target": target,
            "documentId": document_id, "versionId": version_id,
            "chunkId": relationship["chunk_id"], "confidence": relationship["confidence"],
            "model": config.BEDROCK_GRAPH_EXTRACTION_MODEL_ID,
        }
        parameters.append({"query": " ".join(statements), "parameters": params})

    for item in parameters:
        body = json.dumps(item)
        request = AWSRequest(method="POST", url=endpoint + "/openCypher", data=body, headers={"Content-Type": "application/json"})
        SigV4Auth(credentials, "neptune-db", config.AWS_REGION).add_auth(request)
        response = requests.post(endpoint + "/openCypher", data=body, headers=dict(request.headers), timeout=30)
        if response.status_code >= 400:
            raise RuntimeError(f"Neptune indexing failed: HTTP {response.status_code}")
