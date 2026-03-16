import click
import logging
from ..client import NotebookLMClient
from .helpers import with_client, console
from ..recipes.meeting_prep import MeetingPrepRecipe

logger = logging.getLogger(__name__)

@click.group()
def recipe():
    """Automation recipes for complex workflows."""
    pass

@recipe.command("meeting-prep")
@click.argument("company_name")
@click.option("--output", "-o", default="output", help="Output directory")
@with_client
def meeting_prep(ctx, company_name, output, client_auth):
    """Run the Automated Meeting Prep pipeline for a company.
    
    This performs multi-phase research, generates a briefing doc, audio overview,
    and a premium HTML dashboard.
    """
    async def _run():
        async with NotebookLMClient(client_auth) as client:
            recipe_obj = MeetingPrepRecipe(client, company_name, output_dir=output)
            
            with console.status(f"Running Meeting Prep for [bold]{company_name}[/bold]..."):
                html_path = await recipe_obj.run()
                
            console.print(f"\n[green]✓ Meeting Prep Complete![/green]")
            console.print(f"Dashboard: [cyan]file://{html_path.absolute()}[/cyan]")
    
    return _run()
