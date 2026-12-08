from urllib.parse import parse_qs, urlparse

import typer
from loguru import logger

from running_rights_of_way.app import build_app
from running_rights_of_way.errors import RateLimitExceeded
from running_rights_of_way.settings import AppSettings

app = typer.Typer()


@app.command()
def auth():
    """Log in to Polar once and save a refresh token for sync."""
    authorisation = build_app(AppSettings()).authorisation
    print("Open this URL, approve access, then copy the URL you're redirected to:")
    print(f"\n{authorisation.authorise_url()}\n")
    redirect = urlparse(typer.prompt("Paste the redirect URL", hide_input=True))
    authorisation.complete(parse_qs(redirect.query)["code"][0])
    logger.success("Polar token saved")


@app.command()
def sync():
    """Download new Polar runs, walks and hikes with GPS into the local cache."""
    try:
        synced = build_app(AppSettings()).activity_syncer.sync()
    except RateLimitExceeded:
        logger.warning("Hit Polar's rate limit. Progress is saved; run sync again in 15 minutes.")
        raise typer.Exit(1) from None
    logger.success(f"Synced {len(synced)} new activities")


if __name__ == "__main__":
    app()
