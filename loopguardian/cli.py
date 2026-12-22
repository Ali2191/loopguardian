"""Command line."""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from pathlib import Path

import click

from . import __version__, history, notify, service
from . import config as settings
from .detector import Alert, SessionDetector
from .parser import read_session
from .watcher import Watcher, session_files

KINDS = {"tool_loop": "Repeated action", "error_loop": "Repeated error", "stagnation": "No progress"}


def _load(context: click.Context) -> settings.Config:
    try:
        return settings.load(context.obj)
    except settings.ConfigError as error:
        raise click.ClickException(str(error)) from error


def _pid_file() -> Path:
    return settings.home() / "watcher.pid"


def running_pid() -> int | None:
    """The process id of the running watcher, if there is one."""
    try:
        pid = int(_pid_file().read_text())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def _show(alert: Alert, identifier: str | None = None) -> None:
    number = f" #{identifier}" if identifier else ""
    click.secho(f"\n{KINDS[alert.kind]}{number}", fg="yellow", bold=True)
    click.echo(f"  {alert.message}")
    click.echo(f"  {alert.advice}")
    click.secho(f"  session {alert.session}  {alert.project}", dim=True)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("-c", "--config", "path", help="Config file to use.")
@click.version_option(__version__, prog_name="loopguardian")
@click.pass_context
def cli(context: click.Context, path: str | None) -> None:
    """Warns you when a Claude Code session is stuck in a loop."""
    context.obj = path


@cli.command()
@click.pass_context
def start(context: click.Context) -> None:
    """Watch every session until you press Ctrl+C."""
    config = _load(context)
    other = running_pid()
    if other:
        raise click.ClickException(f"LoopGuardian is already running (process {other}).")

    last_sent: dict[str, float] = {}

    def on_alert(alert: Alert) -> None:
        _show(alert, history.add(alert))
        options = config.notifications
        now = time.monotonic()
        recent = now - last_sent.get(alert.session, float("-inf")) < options.throttle_seconds
        if options.enabled and not recent:
            last_sent[alert.session] = now
            notify.send(f"Claude Code: {KINDS[alert.kind].lower()}", alert.message, options.sound)

    watcher = Watcher(config, on_alert)
    settings.home().mkdir(parents=True, exist_ok=True)
    _pid_file().write_text(str(os.getpid()))
    click.echo(f"Watching {watcher.root}. Press Ctrl+C to stop.")
    if not watcher.root.exists():
        click.echo("That folder does not exist yet. It appears when you first use Claude Code.")
    try:
        watcher.run()
    except KeyboardInterrupt:
        click.echo("\nStopped.")
    finally:
        _pid_file().unlink(missing_ok=True)


@cli.command()
@click.argument("session", required=False, type=click.Path(exists=True, path_type=Path))
@click.option("--json", "as_json", is_flag=True, help="Print the alerts as JSON.")
@click.pass_context
def check(context: click.Context, session: Path | None, as_json: bool) -> None:
    """Look for loops in a finished SESSION log (default: the latest one)."""
    config = _load(context)
    if session is None:
        files = sorted(session_files(), key=lambda file: file.stat().st_mtime)
        if not files:
            raise click.ClickException(f"No session logs in {settings.claude_projects()}")
        session = files[-1]
    detector = SessionDetector(session.stem, config.detection)
    alerts = [alert for record in read_session(session) for alert in detector.feed(record)]
    if as_json:
        click.echo(json.dumps([alert.as_dict() for alert in alerts], indent=2))
        return
    click.echo(f"{session}\n{detector.total_calls} tool calls, {detector.total_errors} errors")
    for alert in alerts:
        _show(alert)
    if not alerts:
        click.secho("No loops found.", fg="green")


@cli.command()
@click.pass_context
def status(context: click.Context) -> None:
    """Show whether it is running and what it can see."""
    config = _load(context)
    pid = running_pid()
    now = time.time()
    files = list(session_files())
    active = sum(1 for file in files if now - file.stat().st_mtime < 600)
    alerts = notify.command("", "") is not None
    click.echo(f"Watcher        {f'running (process {pid})' if pid else 'not running'}")
    click.echo(f"At login       {'yes' if service.installed() else 'no'}")
    click.echo(f"Session logs   {len(files)} found, {active} active in the last 10 minutes")
    click.echo(f"Notifications  {'on' if config.notifications.enabled else 'off'}, "
               f"{'supported here' if alerts else 'not supported here: alerts show in the terminal'}")
    click.echo(f"Config         {settings.find(context.obj) or 'defaults'}")
    click.echo(f"Past alerts    {len(history.load())}")


@cli.command()
@click.option("--limit", default=5, show_default=True, help="How many sessions to list.")
@click.pass_context
def analytics(context: click.Context, limit: int) -> None:
    """Summarise recent sessions."""
    config = _load(context)
    files = sorted(session_files(), key=lambda file: file.stat().st_mtime, reverse=True)[:limit]
    if not files:
        raise click.ClickException(f"No session logs in {settings.claude_projects()}")
    click.secho(f"{'SESSION':<38}{'CALLS':>7}{'ERRORS':>8}{'EDITS':>7}{'LOOPS':>7}", bold=True)
    for file in files:
        detector = SessionDetector(file.stem, config.detection)
        loops = sum(len(detector.feed(record)) for record in read_session(file))
        click.echo(f"{file.stem[:36]:<38}{detector.total_calls:>7}{detector.total_errors:>8}"
                   f"{detector.total_edits:>7}{loops:>7}")


@cli.command("history")
@click.option("--json", "as_json", is_flag=True, help="Print everything as JSON.")
def show_history(as_json: bool) -> None:
    """List past alerts."""
    entries = history.load()
    if as_json:
        click.echo(json.dumps(entries, indent=2))
        return
    if not entries:
        click.echo("No alerts yet.")
    for entry in entries[-20:]:
        mark = {True: " (right)", False: " (wrong)"}.get(entry.get("correct"), "")
        click.echo(f"#{entry['id']}  {entry['time'][:16].replace('T', ' ')}  "
                   f"{KINDS.get(entry['kind'], entry['kind'])}{mark}: {entry['message']}")


@cli.command()
@click.argument("alert_id")
@click.option("--right/--wrong", "correct", required=True, help="Was the alert a real loop?")
@click.pass_context
def feedback(context: click.Context, alert_id: str, correct: bool) -> None:
    """Say whether an alert was right. Wrong ones make it less sensitive."""
    config = _load(context)
    entry = history.mark(alert_id.lstrip("#"), correct)
    if entry is None:
        raise click.ClickException(f"No alert #{alert_id.lstrip('#')}. See `loopguardian history`.")
    if correct:
        click.echo("Thanks, noted.")
        return
    wrong = Counter(item["kind"] for item in history.load() if item.get("correct") is False)
    if wrong[entry["kind"]] % 3:
        left = 3 - wrong[entry["kind"]] % 3
        click.echo(f"Noted. After {left} more wrong of this kind, it needs stronger signs to alert.")
        return
    name = {"tool_loop": "tool_call_repeats", "error_loop": "error_repeats",
            "stagnation": "stagnation_minutes"}[entry["kind"]]
    step = 5 if name == "stagnation_minutes" else 1
    value = min(getattr(config.detection, name) + step, settings.LIMITS[name][1])
    setattr(config.detection, name, value)
    path = settings.save(config, settings.find(context.obj))
    click.echo(f"Noted. detection.{name} is now {value} in {path}. Restart the watcher to use it.")


@cli.command()
@click.pass_context
def validate(context: click.Context) -> None:
    """Check the config file."""
    config = _load(context)
    click.secho(f"OK: {settings.find(context.obj) or 'no config file, using defaults'}", fg="green")
    click.echo(json.dumps(config.as_dict(), indent=2))


@cli.command()
def setup() -> None:
    """Answer a few questions and write the config."""
    config = settings.Config()
    level = click.prompt("How easily should it warn you?",
                         type=click.Choice(["early", "normal", "late"]), default="normal")
    values = {"early": (2, 2, 5), "normal": (3, 3, 10), "late": (5, 5, 20)}[level]
    config.detection = settings.Detection(*values)
    config.notifications.enabled = click.confirm("Show desktop notifications?", default=True)
    if config.notifications.enabled:
        config.notifications.sound = click.confirm("With sound?", default=True)
    click.echo(f"Saved {settings.save(config)}")
    if config.notifications.enabled and not notify.send("LoopGuardian", "Notifications work.",
                                                        config.notifications.sound):
        click.echo("This system cannot show notifications, so alerts will appear in the terminal.")
    click.echo("Run `loopguardian start`, or `loopguardian service install` to start it at login.")


@cli.command("test-notification")
def test_notification() -> None:
    """Send yourself a test notification."""
    if not notify.send("LoopGuardian", "This is what an alert looks like."):
        raise click.ClickException("This system could not show a notification.")
    click.echo("Sent.")


@cli.group("service")
def service_group() -> None:
    """Start the watcher automatically at login."""


@service_group.command("install")
def service_install() -> None:
    """Start now, and at every login."""
    try:
        click.echo(f"Installed {service.install()}")
    except service.ServiceError as error:
        raise click.ClickException(str(error)) from error


@service_group.command("uninstall")
def service_uninstall() -> None:
    """Stop, and no longer start at login."""
    try:
        click.echo("Removed." if service.uninstall() else "It was not installed.")
    except service.ServiceError as error:
        raise click.ClickException(str(error)) from error


def main() -> None:
    cli(prog_name="loopguardian")
