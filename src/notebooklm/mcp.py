import asyncio
import sys
import os
from typing import Optional, List, Dict, Any

from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server.stdio import stdio_server

from notebooklm import NotebookLMClient, ArtifactType
from notebooklm.auth import load_auth_from_storage, fetch_tokens, AuthTokens

# Create a server instance
server = Server("notebooklm")

async def get_client() -> NotebookLMClient:
    """Initialize the NotebookLM client using stored credentials."""
    # The library respects NOTEBOOKLM_HOME and default paths
    cookies = load_auth_from_storage()
    csrf, session_id = await fetch_tokens(cookies)
    auth = AuthTokens(cookies=cookies, csrf_token=csrf, session_id=session_id)
    return NotebookLMClient(auth)

@server.list_tools()
async def handle_list_tools() -> List[types.Tool]:
    """List available tools for NotebookLM."""
    return [
        # --- Notebook management ---
        types.Tool(
            name="list_notebooks",
            description="List all NotebookLM notebooks for the authenticated user.",
            inputSchema={"type": "object", "properties": {}},
        ),
        types.Tool(
            name="create_notebook",
            description="Create a new NotebookLM notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "The title of the notebook"}
                },
                "required": ["title"],
            },
        ),
        types.Tool(
            name="delete_notebook",
            description="Delete a NotebookLM notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook to delete"}
                },
                "required": ["notebook_id"],
            },
        ),

        # --- Source management ---
        types.Tool(
            name="list_sources",
            description="List all sources in a notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"}
                },
                "required": ["notebook_id"],
            },
        ),
        types.Tool(
            name="add_source",
            description="Add a source (URL, YouTube, or local file) to a notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "url": {"type": "string", "description": "The URL or local path to the source"}
                },
                "required": ["notebook_id", "url"],
            },
        ),
        types.Tool(
            name="delete_source",
            description="Delete a source from a notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "source_id": {"type": "string", "description": "The ID of the source to delete"}
                },
                "required": ["notebook_id", "source_id"],
            },
        ),
        types.Tool(
            name="source_wait",
            description="Wait for a source to finish processing and become ready.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "source_id": {"type": "string", "description": "The ID of the source"},
                    "timeout": {"type": "integer", "description": "Optional timeout in seconds (default: 600)"}
                },
                "required": ["notebook_id", "source_id"],
            },
        ),

        # --- Chat ---
        types.Tool(
            name="ask_question",
            description="Ask a question about the content in a notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "query": {"type": "string", "description": "The question to ask"},
                    "conversation_id": {"type": "string", "description": "Optional conversation ID to continue a thread"},
                    "save_as_note": {"type": "boolean", "description": "Whether to save the answer as a notebook note"}
                },
                "required": ["notebook_id", "query"],
            },
        ),

        # --- Content Generation ---
        types.Tool(
            name="generate_audio",
            description="Generate an Audio Overview (podcast) from notebook sources.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "instructions": {"type": "string", "description": "Optional custom instructions for the generation"},
                    "format": {"type": "string", "enum": ["deep-dive", "brief", "critique", "debate"], "description": "Podcast format"}
                },
                "required": ["notebook_id"],
            },
        ),
        types.Tool(
            name="generate_video",
            description="Generate an AI video from notebook sources.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "instructions": {"type": "string", "description": "Instructions for the video style/content"}
                },
                "required": ["notebook_id", "instructions"],
            },
        ),
        types.Tool(
            name="generate_quiz",
            description="Generate a study quiz from notebook sources.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"], "description": "Quiz difficulty"}
                },
                "required": ["notebook_id"],
            },
        ),

        # --- Artifacts & Downloads ---
        types.Tool(
            name="list_artifacts",
            description="List all generated artifacts (audio, video, etc.) in a notebook.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"}
                },
                "required": ["notebook_id"],
            },
        ),
        types.Tool(
            name="artifact_wait",
            description="Wait for a generation task to complete.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "task_id": {"type": "string", "description": "The ID of the generation task"},
                    "timeout": {"type": "integer", "description": "Optional timeout in seconds (default: 1200)"}
                },
                "required": ["notebook_id", "task_id"],
            },
        ),
        types.Tool(
            name="download_artifact",
            description="Download a generated artifact to the local filesystem.",
            inputSchema={
                "type": "object",
                "properties": {
                    "notebook_id": {"type": "string", "description": "The ID of the notebook"},
                    "artifact_id": {"type": "string", "description": "The ID of the artifact to download"},
                    "output_path": {"type": "string", "description": "Local path where to save the file"}
                },
                "required": ["notebook_id", "artifact_id", "output_path"],
            },
        ),
    ]

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: Optional[Dict[str, Any]]
) -> List[types.TextContent]:
    """Handle tool execution requests."""
    if not arguments:
        arguments = {}

    async with await get_client() as client:
        # --- Notebooks ---
        if name == "list_notebooks":
            notebooks = await client.notebooks.list()
            return [types.TextContent(type="text", text="\n".join([f"- {nb.title} (ID: {nb.id})" for nb in notebooks]))]

        elif name == "create_notebook":
            nb = await client.notebooks.create(arguments["title"])
            return [types.TextContent(type="text", text=f"Created notebook: {nb.title} (ID: {nb.id})")]

        elif name == "delete_notebook":
            await client.notebooks.delete(arguments["notebook_id"])
            return [types.TextContent(type="text", text=f"Deleted notebook {arguments['notebook_id']}.")]

        # --- Sources ---
        elif name == "list_sources":
            sources = await client.sources.list(arguments["notebook_id"])
            return [types.TextContent(type="text", text="\n".join([f"- {s.title} (ID: {s.id}, Status: {s.status})" for s in sources]))]

        elif name == "add_source":
            nb_id = arguments["notebook_id"]
            url = arguments["url"]
            # Library handles local paths vs URLs automatically in most cases
            result = await client.sources.add_url(nb_id, url)
            return [types.TextContent(type="text", text=f"Added source '{result.title}' (ID: {result.id}) to notebook {nb_id}.")]

        elif name == "delete_source":
            await client.sources.delete(arguments["notebook_id"], arguments["source_id"])
            return [types.TextContent(type="text", text=f"Deleted source {arguments['source_id']} from notebook {arguments['notebook_id']}.")]

        elif name == "source_wait":
            result = await client.sources.wait(arguments["notebook_id"], arguments["source_id"], timeout=arguments.get("timeout", 600))
            return [types.TextContent(type="text", text=f"Source {arguments['source_id']} is now {result.status}.")]

        # --- Chat ---
        elif name == "ask_question":
            res = await client.chat.ask(
                arguments["notebook_id"], 
                arguments["query"], 
                conversation_id=arguments.get("conversation_id"),
                save_as_note=arguments.get("save_as_note", False)
            )
            return [types.TextContent(type="text", text=f"Answer: {res.answer}\nConversation ID: {res.conversation_id}")]

        # --- Generation ---
        elif name == "generate_audio":
            task_id = await client.artifacts.generate_audio(
                arguments["notebook_id"], 
                instructions=arguments.get("instructions"),
                format=arguments.get("format", "deep-dive")
            )
            return [types.TextContent(type="text", text=f"Started audio generation. Task ID: {task_id}")]

        elif name == "generate_video":
            task_id = await client.artifacts.generate_video(arguments["notebook_id"], arguments["instructions"])
            return [types.TextContent(type="text", text=f"Started video generation. Task ID: {task_id}")]

        elif name == "generate_quiz":
            task_id = await client.artifacts.generate_quiz(arguments["notebook_id"], difficulty=arguments.get("difficulty", "medium"))
            return [types.TextContent(type="text", text=f"Started quiz generation. Task ID: {task_id}")]

        # --- Artifacts & Downloads ---
        elif name == "list_artifacts":
            artifacts = await client.artifacts.list(arguments["notebook_id"])
            return [types.TextContent(type="text", text="\n".join([f"- {a.title} ({a.kind.value}) ID: {a.id}, Status: {a.status}" for a in artifacts]))]

        elif name == "artifact_wait":
            result = await client.artifacts.wait(arguments["notebook_id"], arguments["task_id"], timeout=arguments.get("timeout", 1200))
            return [types.TextContent(type="text", text=f"Task {arguments['task_id']} completed with status: {result.status}")]

        elif name == "download_artifact":
            # Determine artifact type from ID or just use audio as default for download if not specified?
            # Actually client.download needs the type. We can fetch the artifact info first.
            nb_id = arguments["notebook_id"]
            art_id = arguments["artifact_id"]
            path = arguments["output_path"]
            
            # Fetch artifact to get its kind
            all_art = await client.artifacts.list(nb_id)
            target = next((a for a in all_art if a.id == art_id), None)
            if not target:
                raise ValueError(f"Artifact {art_id} not found in notebook {nb_id}")
            
            await client.artifacts.download(nb_id, target.kind, path, artifact_id=art_id)
            return [types.TextContent(type="text", text=f"Downloaded {target.kind.value} artifact to {path}")]

        else:
            raise ValueError(f"Unknown tool: {name}")

async def run_server():
    """Run the MCP server using stdio transport."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="notebooklm",
                server_version="0.1.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

def main():
    """Main entry point for the MCP server."""
    asyncio.run(run_server())

if __name__ == "__main__":
    main()
