from __future__ import annotations

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from .apply import ApplySummary, apply
from .config import load_config
from .errors import TransferError
from .plan import PlanSummary, plan
from .validate import StackReport, validate


def main(argv: list[str] | None = None) -> int:
    """Run the tool and return the process exit code."""
    args = _build_parser().parse_args(argv)
    try:
        return _run_command(args)
    except TransferError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cmangos-expansion-transfer", description="Copy one CMaNGOS character between expansions.",)
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('cmangos-expansion-transfer')}", help="Show the version and exit")
    commands = parser.add_subparsers(dest="command", required=True)

    validate_command = commands.add_parser("validate", help="Check the config and the two server stacks")
    validate_command.add_argument("--config", required=True, type=Path, help="TOML config file")

    plan_command = commands.add_parser("plan", help="Plan one character copy and write its report")
    plan_command.add_argument("--config", required=True, type=Path, help="TOML config file")
    plan_command.add_argument("--character", required=True, help="source character name")
    plan_command.add_argument("--account", required=True, help="target realmd account name")
    plan_command.add_argument("--report", required=True, type=Path, help="report file to write; refused when it exists")

    apply_command = commands.add_parser("apply", help="Apply a reviewed plan to the target characters database")
    apply_command.add_argument("--config", required=True, type=Path, help="TOML config file")
    apply_command.add_argument("--character", required=True, help="source character name")
    apply_command.add_argument("--account", required=True, help="target realmd account name")
    apply_command.add_argument("--report", required=True, type=Path, help="reviewed plan report; it is read, never written")
    apply_command.add_argument("--backup", required=True, type=Path, help="file to dump the target characters database into")
    return parser


def _run_command(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.command == "plan":
        summary = plan(config, args.character, args.account, args.report)
        print(_format_plan_summary(summary))
        return 0
    if args.command == "apply":
        summary = apply(config, args.character, args.account, args.report, args.backup)
        print(_format_apply_summary(summary))
        return 0
    if args.command == "validate":
        report = validate(config)
        print(_format_stack("source", report.source))
        print(_format_stack("target", report.target))
        print("Validation OK!")
        return 0
    raise ValueError(f"unknown command: {args.command}")


def _format_plan_summary(summary: PlanSummary) -> str:
    return "\n".join(
        [
            f"plan: {summary.character_name} (source GUID {summary.source_guid}), target account `{summary.account_name}`",
            f"  report: {summary.report_path}",
            f"  kept: {summary.kept}",
            f"  mapped: {summary.mapped}",
            f"  dropped: {summary.dropped}",
            f"  reset: {summary.reset}",
        ]
    )


def _format_apply_summary(summary: ApplySummary) -> str:
    return "\n".join(
        [
            f"copy: {summary.character_name} (source GUID {summary.source_guid}) -> target GUID {summary.target_guid}",
            f"  account: {summary.account_name}",
            f"  backup: {summary.backup_path}",
            f"  written: {summary.rows_written} rows in {summary.tables_written} tables",
        ]
    )


def _format_stack(label: str, report: StackReport) -> str:
    return "\n".join(
        [
            f"{label}: {report.expansion}",
            f"  world version: {report.world_version or 'unknown'}",
            f"  creature AI: {report.creature_ai_version or 'not installed'}",
            f"  characters revision: {report.characters_required}",
            f"  realmd revision: {report.realmd_required}",
        ]
    )
