from __future__ import annotations

import asyncio
import sys

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel


async def main():
    console = Console()

    console.print(
        Panel(
            "[bold cyan]Multi-Agent Academic Research System[/bold cyan]\n"
            "[dim]4개의 AI 에이전트가 협력하여 학술 논문을 검색하고 리포트를 생성합니다.[/dim]",
            border_style="cyan",
        )
    )

    # Parse mode flag
    args = sys.argv[1:]
    mode = "research"
    if "--study" in args:
        mode = "study"
        args.remove("--study")
    elif "-s" in args:
        mode = "study"
        args.remove("-s")

    # Get query from args or interactive prompt
    if args:
        query = " ".join(args)
    else:
        query = console.input("[bold]검색할 연구 주제를 입력하세요:[/bold] ").strip()
        if not query:
            console.print("[red]주제가 입력되지 않았습니다.[/red]")
            sys.exit(1)

        if mode == "research":
            choice = console.input("[bold]모드 선택 — 1) 논문 리서치  2) 학습 가이드  [1/2]:[/bold] ").strip()
            if choice == "2":
                mode = "study"

    console.print()

    from src.pipeline import run_research_pipeline

    try:
        report = await run_research_pipeline(query, mode=mode)
    except Exception as e:
        console.print(f"\n[bold red]오류 발생:[/bold red] {e}")
        raise

    # Render report in terminal
    console.print()
    label = "학습 가이드" if mode == "study" else "최종 리서치 리포트"
    console.print(Panel(f"[bold]{label}[/bold]", border_style="magenta"))
    console.print(Markdown(report.report_markdown))

    console.print(
        f"\n[bold green]완료![/bold green] 총 {len(report.papers)}개 논문 기반으로 작성되었습니다."
    )


if __name__ == "__main__":
    asyncio.run(main())
