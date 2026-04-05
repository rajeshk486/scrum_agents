#!/usr/bin/env python3
"""
tools/linear_client.py — Linear GraphQL API wrapper.

All calls are non-blocking on failure: raises LinearError on hard failure,
returns None on soft failure (caller decides whether to continue pipeline).

Usage:
    from tools.linear_client import LinearClient
    client = LinearClient()
    project = client.create_project(prd_id=1, filename="test.txt")
"""

import os
import sys
import time
import json
import requests

# ── Constants (resolved at runtime from .env / env vars) ─────────────────────

ENDPOINT = "https://api.linear.app/graphql"
MAX_RETRIES = 3
RETRY_BACKOFF = 2  # seconds between retries on 429

# Workflow state IDs (resolved once per client instance via get_workflow_states)
# These are the canonical names we accept from callers:
STATE_ALIASES = {
    "todo":        "Todo",
    "backlog":     "Backlog",
    "inprogress":  "In Progress",
    "in_progress": "In Progress",
    "inreview":    "In Review",
    "in_review":   "In Review",
    "done":        "Done",
    "canceled":    "Canceled",
    "cancelled":   "Canceled",
}

# The 6 EPICs in the pipeline — keyed by epic number (1–6)
EPIC_DEFINITIONS = {
    1: ("EPIC 1 — Intake & Extraction",
        "Register PRD, parse file, validate content, initialise pipeline."),
    2: ("EPIC 2 — Tech PRD Writing",
        "PO-1 writes all 10 structured Tech PRD sections."),
    3: ("EPIC 3 — Technical Specification",
        "Add NFRs, API contracts, data models, generate TechSpec doc."),
    4: ("EPIC 4 — PRD Review",
        "SM-1 runs 40-point checklist, raises gaps and feedback."),
    5: ("EPIC 5 — Gap Resolution",
        "PO-1 addresses every open gap. One FIX-XXX ticket per gap."),
    6: ("EPIC 6 — Final Approval",
        "Human QA sign-off, close all epics, generate final TechPRD."),
}


# ── Exceptions ───────────────────────────────────────────────────────────────

class LinearError(Exception):
    """Raised on unrecoverable Linear API errors."""


# ── Client ───────────────────────────────────────────────────────────────────

class LinearClient:

    def __init__(self):
        # Load from environment (already set by .env or shell)
        api_key = os.environ.get("LINEAR_API_KEY", "")
        if not api_key:
            # Try loading from project .env manually
            api_key = self._load_env_key()
        if not api_key:
            raise LinearError("LINEAR_API_KEY not set — check .env")

        self._headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
        }
        self._team_uuid: str | None = None
        self._states: dict[str, str] | None = None  # name → id

    # ── Internal helpers ──────────────────────────────────────────────────

    @staticmethod
    def _load_env_key() -> str:
        """Read LINEAR_API_KEY from project .env without requiring python-dotenv."""
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env_path = os.path.join(base, ".env")
        if not os.path.exists(env_path):
            return ""
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("LINEAR_API_KEY="):
                    return line.split("=", 1)[1].strip()
        return ""

    def _graphql(self, query: str, variables: dict | None = None) -> dict:
        """Execute a GraphQL query/mutation with retry on 429."""
        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = requests.post(
                    ENDPOINT,
                    json=payload,
                    headers=self._headers,
                    timeout=15,
                )
            except requests.RequestException as exc:
                if attempt == MAX_RETRIES:
                    raise LinearError(f"Network error after {MAX_RETRIES} tries: {exc}")
                time.sleep(RETRY_BACKOFF)
                continue

            if resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After", RETRY_BACKOFF))
                print(f"[linear] Rate limited — waiting {wait}s (attempt {attempt}/{MAX_RETRIES})",
                      file=sys.stderr)
                time.sleep(wait)
                continue

            if resp.status_code == 401:
                raise LinearError("LINEAR_API_KEY is invalid or expired")

            if not resp.ok:
                raise LinearError(f"HTTP {resp.status_code}: {resp.text[:200]}")

            data = resp.json()
            if "errors" in data:
                msg = "; ".join(e.get("message", str(e)) for e in data["errors"])
                raise LinearError(f"GraphQL error: {msg}")

            return data.get("data", {})

        raise LinearError(f"Failed after {MAX_RETRIES} attempts")

    # ── Bootstrap ─────────────────────────────────────────────────────────

    def get_team_uuid(self) -> str:
        """Resolve team key (e.g. 'SCR') → UUID. Cached after first call."""
        if self._team_uuid:
            return self._team_uuid

        team_key = os.environ.get("LINEAR_TEAM_ID", "")
        if not team_key:
            base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            env_path = os.path.join(base, ".env")
            with open(env_path) as f:
                for line in f:
                    if line.startswith("LINEAR_TEAM_ID="):
                        team_key = line.split("=", 1)[1].strip()

        data = self._graphql("{ teams { nodes { id key } } }")
        for team in data.get("teams", {}).get("nodes", []):
            if team["key"] == team_key:
                self._team_uuid = team["id"]
                return self._team_uuid

        raise LinearError(f"Team with key '{team_key}' not found in Linear")

    def get_workflow_states(self) -> dict[str, str]:
        """Return dict of state name → Linear state UUID. Cached."""
        if self._states:
            return self._states

        team_id = self.get_team_uuid()
        query = """
        query($teamId: ID!) {
            workflowStates(filter: { team: { id: { eq: $teamId } } }) {
                nodes { id name }
            }
        }
        """
        data = self._graphql(query, {"teamId": team_id})
        self._states = {
            node["name"]: node["id"]
            for node in data.get("workflowStates", {}).get("nodes", [])
        }
        return self._states

    def _resolve_state(self, state_name: str) -> str:
        """Resolve a caller-supplied state name to a Linear state UUID."""
        canonical = STATE_ALIASES.get(state_name.lower(), state_name)
        states = self.get_workflow_states()
        if canonical not in states:
            available = list(states.keys())
            raise LinearError(
                f"State '{state_name}' not found. Available: {available}"
            )
        return states[canonical]

    # ── Projects ──────────────────────────────────────────────────────────

    def create_project(self, prd_id: int, filename: str) -> dict:
        """
        Create a Linear project for this PRD.
        Returns: { 'id': str, 'url': str, 'name': str }
        """
        team_id = self.get_team_uuid()
        name = f"PRD-{prd_id:03d}: {filename}"
        description = (
            f"PRD Hardening Pipeline — automated processing of '{filename}'.\n"
            f"Managed by Scrum Agent Ecosystem (SM-1 / PO-1)."
        )

        mutation = """
        mutation($input: ProjectCreateInput!) {
            projectCreate(input: $input) {
                success
                project { id name url }
            }
        }
        """
        data = self._graphql(mutation, {
            "input": {
                "name": name,
                "description": description,
                "teamIds": [team_id],
                "color": "#6366f1",
            }
        })

        result = data.get("projectCreate", {})
        if not result.get("success"):
            raise LinearError("projectCreate returned success=false")

        project = result["project"]
        return {"id": project["id"], "url": project.get("url", ""), "name": project["name"]}

    def update_project_status(self, project_id: str, status: str) -> bool:
        """
        Update project status.
        Valid status values: 'planned' | 'started' | 'paused' | 'completed' | 'cancelled'
        """
        mutation = """
        mutation($id: String!, $input: ProjectUpdateInput!) {
            projectUpdate(id: $id, input: $input) {
                success
            }
        }
        """
        data = self._graphql(mutation, {"id": project_id, "input": {"state": status}})
        return data.get("projectUpdate", {}).get("success", False)

    # ── Issues (Epics and Tickets) ─────────────────────────────────────────

    def create_epic(self, project_id: str, epic_num: int) -> dict:
        """
        Create a parent issue that acts as EPIC <epic_num>.
        Returns: { 'id': str, 'url': str, 'title': str }
        """
        team_id = self.get_team_uuid()
        title, description = EPIC_DEFINITIONS[epic_num]
        todo_state = self._resolve_state("Todo")

        mutation = """
        mutation($input: IssueCreateInput!) {
            issueCreate(input: $input) {
                success
                issue { id title url }
            }
        }
        """
        data = self._graphql(mutation, {
            "input": {
                "title": title,
                "description": description,
                "teamId": team_id,
                "projectId": project_id,
                "stateId": todo_state,
            }
        })

        result = data.get("issueCreate", {})
        if not result.get("success"):
            raise LinearError(f"issueCreate for EPIC {epic_num} returned success=false")

        issue = result["issue"]
        return {"id": issue["id"], "url": issue.get("url", ""), "title": issue["title"]}

    def create_ticket(self, epic_id: str, project_id: str,
                      title: str, description: str = "") -> dict:
        """
        Create a child ticket under an epic.
        Returns: { 'id': str, 'url': str }
        """
        team_id = self.get_team_uuid()
        todo_state = self._resolve_state("Todo")

        mutation = """
        mutation($input: IssueCreateInput!) {
            issueCreate(input: $input) {
                success
                issue { id title url }
            }
        }
        """
        data = self._graphql(mutation, {
            "input": {
                "title": title,
                "description": description,
                "teamId": team_id,
                "projectId": project_id,
                "parentId": epic_id,
                "stateId": todo_state,
            }
        })

        result = data.get("issueCreate", {})
        if not result.get("success"):
            raise LinearError(f"issueCreate for ticket '{title}' returned success=false")

        issue = result["issue"]
        return {"id": issue["id"], "url": issue.get("url", "")}

    def create_gap_ticket(self, epic_id: str, project_id: str,
                          gap_code: str, title: str,
                          description: str, severity: str) -> dict:
        """
        Create a FIX-XXX gap resolution ticket under EPIC 5.
        Returns: { 'id': str, 'url': str }
        """
        team_id = self.get_team_uuid()
        inprogress_state = self._resolve_state("In Progress")

        full_title = f"[{gap_code}] [{severity}] {title}"
        full_desc = (
            f"**Gap Code:** {gap_code}\n"
            f"**Severity:** {severity}\n\n"
            f"**Description:**\n{description}\n\n"
            f"_Raised by SM-1. Must be addressed by PO-1._"
        )

        mutation = """
        mutation($input: IssueCreateInput!) {
            issueCreate(input: $input) {
                success
                issue { id title url }
            }
        }
        """
        data = self._graphql(mutation, {
            "input": {
                "title": full_title,
                "description": full_desc,
                "teamId": team_id,
                "projectId": project_id,
                "parentId": epic_id,
                "stateId": inprogress_state,
            }
        })

        result = data.get("issueCreate", {})
        if not result.get("success"):
            raise LinearError(f"issueCreate for gap ticket {gap_code} returned success=false")

        issue = result["issue"]
        return {"id": issue["id"], "url": issue.get("url", "")}

    # ── Status Updates ────────────────────────────────────────────────────

    def update_issue_status(self, issue_id: str, state_name: str) -> bool:
        """
        Update an issue (epic or ticket) to the given state name.
        state_name: 'Todo' | 'InProgress' | 'InReview' | 'Done' | 'Canceled'
        """
        state_id = self._resolve_state(state_name)

        mutation = """
        mutation($id: String!, $input: IssueUpdateInput!) {
            issueUpdate(id: $id, input: $input) {
                success
            }
        }
        """
        data = self._graphql(mutation, {
            "id": issue_id,
            "input": {"stateId": state_id}
        })
        return data.get("issueUpdate", {}).get("success", False)

    # ── Labels ────────────────────────────────────────────────────────────────

    def get_team_labels(self) -> dict[str, str]:
        """
        Fetch all labels accessible in the workspace (no team filter).
        Returns dict of lowercase(label_name) → linear_id.
        Case-insensitive so 'Bug' and 'bug' resolve to the same ID.
        Fetches up to 250 labels to cover workspace + team-scoped labels.
        """
        query = "{ issueLabels(first: 250) { nodes { id name color } } }"
        data  = self._graphql(query)
        return {
            node["name"].lower(): node["id"]
            for node in data.get("issueLabels", {}).get("nodes", [])
        }

    def get_or_create_label(self, name: str, color: str, description: str = "") -> str:
        """
        Idempotently create a Linear label. Returns the label's UUID.
        If a label with this name already exists for the team, returns its ID.
        """
        existing = self.get_team_labels()
        if name in existing:
            return existing[name]

        team_id = self.get_team_uuid()
        mutation = """
        mutation($input: IssueLabelCreateInput!) {
            issueLabelCreate(input: $input) {
                success
                issueLabel { id name color }
            }
        }
        """
        data = self._graphql(mutation, {
            "input": {
                "name": name,
                "color": color,
                "teamId": team_id,
                "description": description,
            }
        })
        result = data.get("issueLabelCreate", {})
        if not result.get("success"):
            raise LinearError(f"issueLabelCreate failed for label '{name}'")
        return result["issueLabel"]["id"]

    def setup_sprint_labels(self) -> dict[str, str]:
        """
        Create all standard sprint pipeline labels idempotently.
        Returns dict of label_name → linear_id.

        Labels created:
          Issue type:  story, bug, task, blocker, epic
          Tech:        frontend, backend, fullstack, qa
          Priority:    P0-blocker, P1-critical, P2-normal, P3-nice-to-have
        """
        label_defs = [
            # (name, hex_color, description)
            ("story",           "#0ea5e9", "User story — As a... I want... So that..."),
            ("bug",             "#ef4444", "Defect raised by QA-1"),
            ("task",            "#6b7280", "Sub-task under a story (UI or API work)"),
            ("blocker",         "#1f2937", "Blocking progress — requires immediate attention"),
            ("epic",            "#8b5cf6", "Top-level feature group"),
            ("frontend",        "#f59e0b", "UI-1 work — React/Next.js"),
            ("backend",         "#10b981", "BE-1 work — FastAPI/Python/SQLite"),
            ("fullstack",       "#06b6d4", "Requires both UI-1 and BE-1"),
            ("qa",              "#ec4899", "QA-1 work — Playwright"),
            ("P0-blocker",      "#dc2626", "Critical — blocks release"),
            ("P1-critical",     "#ea580c", "Must fix before dev starts"),
            ("P2-normal",       "#ca8a04", "Should fix, can parallelize"),
            ("P3-nice-to-have", "#16a34a", "Nice to have — low priority"),
        ]

        result = {}
        for name, color, desc in label_defs:
            label_id = self.get_or_create_label(name, color, desc)
            result[name] = label_id
            print(f"[linear] ✓ Label: {name} ({label_id[:8]}...)")

        return result

    # ── Story Issues ──────────────────────────────────────────────────────────

    def create_story_issue(
        self,
        project_id: str,
        parent_epic_id: str,
        story_code: str,
        title: str,
        description: str,
        label_ids: list[str],
        story_points: int,
    ) -> dict:
        """
        Create a Linear issue representing a user story.

        The issue is created as a child of the appropriate Epic issue,
        tagged with type (story) + tech (frontend/backend/fullstack) labels,
        and set to Backlog status.

        Returns: { 'id': str, 'url': str }
        """
        team_id = self.get_team_uuid()

        # Use Backlog state if available, fall back to Todo
        states = self.get_workflow_states()
        state_id = states.get("Backlog") or states.get("Todo")
        if not state_id:
            raise LinearError("No 'Backlog' or 'Todo' workflow state found")

        mutation = """
        mutation($input: IssueCreateInput!) {
            issueCreate(input: $input) {
                success
                issue { id title url }
            }
        }
        """
        data = self._graphql(mutation, {
            "input": {
                "title": f"[{story_code}] {title}",
                "description": description,
                "teamId": team_id,
                "projectId": project_id,
                "parentId": parent_epic_id,
                "stateId": state_id,
                "labelIds": label_ids,
                "estimate": story_points,  # Linear story points field
            }
        })

        result = data.get("issueCreate", {})
        if not result.get("success"):
            raise LinearError(f"issueCreate for story '{story_code}' returned success=false")

        issue = result["issue"]
        return {"id": issue["id"], "url": issue.get("url", "")}

    def update_story_labels(self, issue_id: str, label_ids: list[str]) -> bool:
        """Replace all labels on an issue with the provided label_ids list."""
        mutation = """
        mutation($id: String!, $input: IssueUpdateInput!) {
            issueUpdate(id: $id, input: $input) {
                success
            }
        }
        """
        data = self._graphql(mutation, {
            "id": issue_id,
            "input": {"labelIds": label_ids}
        })
        return data.get("issueUpdate", {}).get("success", False)
