from __future__ import annotations

from datetime import datetime

from rich.console import Console
from rich.panel import Panel

from src.agents.orchestrator import OrchestratorAgent
from src.agents.reporter import ReporterAgent
from src.agents.researcher import ResearcherAgent
from src.agents.verifier import VerifierAgent
from src.config import OUTPUT_DIR
from src.models.schemas import ResearchReport


def save_report(report: ResearchReport, mode: str = "research") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    prefix = "study" if mode == "study" else "report"
    path = OUTPUT_DIR / f"{prefix}_{ts}.txt"
    path.write_text(report.report_markdown, encoding="utf-8")
    return str(path)


async def run_research_pipeline(user_query: str, mode: str = "research") -> ResearchReport:
    console = Console()
    mode_label = "학습 가이드" if mode == "study" else "리서치 리포트"

    console.print(Panel(f"[bold]{user_query}[/bold]", title="연구 주제", border_style="cyan"))
    console.print(f"  [cyan]모드:[/cyan] {mode_label}")
    console.print()

    # Stage 1: Orchestrator
    orchestrator = OrchestratorAgent()
    with console.status("[bold blue]1/4 질문 분석 중..."):
        search_query = await orchestrator.analyze(user_query)
    console.print(f"  [green]키워드:[/green] {', '.join(search_query.keywords_en)}")
    console.print(f"  [green]분야:[/green] {search_query.search_scope}")
    console.print(f"  [green]기간:[/green] {search_query.date_range or '전체'}")
    console.print(f"  [dim]{search_query.reasoning}[/dim]")
    console.print()

    # Stage 2: Researcher
    researcher = ResearcherAgent()
    with console.status("[bold green]2/4 논문 검색 중..."):
        papers = await researcher.search(search_query)
    console.print(f"  [green]수집 완료:[/green] {len(papers)}개 논문")
    if not papers:
        console.print("[red]검색 결과가 없습니다.[/red]")
        return ResearchReport(
            query=search_query,
            report_markdown="# 검색 결과 없음\n\n해당 주제에 대한 논문을 찾지 못했습니다.",
            generated_at=datetime.now(),
        )
    console.print()

    # Stage 3: Verifier
    verifier = VerifierAgent()
    with console.status("[bold yellow]3/4 논문 검증 중..."):
        verified = await verifier.verify(papers, search_query)
    console.print(f"  [green]검증 통과:[/green] {len(verified)}개 논문")
    if not verified:
        console.print("[red]검증을 통과한 논문이 없습니다.[/red]")
        return ResearchReport(
            query=search_query,
            report_markdown="# 검증 통과 논문 없음\n\n수집된 논문 중 신뢰도/관련도 기준을 충족하는 논문이 없습니다.",
            generated_at=datetime.now(),
        )
    console.print()

    # Stage 4: Reporter
    reporter = ReporterAgent(mode=mode)
    status_msg = "4/4 학습 가이드 작성 중..." if mode == "study" else "4/4 리포트 작성 중..."
    with console.status(f"[bold magenta]{status_msg}"):
        report = await reporter.generate(verified, search_query)
    console.print(f"  [green]{mode_label} 생성 완료[/green]")
    console.print()

    # Save
    path = save_report(report, mode=mode)
    console.print(f"  [dim]저장 위치: {path}[/dim]")

    return report
