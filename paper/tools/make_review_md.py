"""Build review/<name>.md from the LaTeX sources for Plannotator: trace-card boxes become plain headings, citations resolve."""
import pathlib, re, subprocess, sys

paper = pathlib.Path(__file__).resolve().parents[1]
out = paper / "review" / "pandoc-src" / "sections"
out.mkdir(parents=True, exist_ok=True)
for f in (paper / "sections").glob("*.tex"):
    s = f.read_text()
    if f.name == "appendix_traces.tex":
        a = s.index("% ---- trace-card layout"); b = s.index("\n", s.index("% ----", a + 10))
        s = s[:a] + r"""\newenvironment{tracecard}[3]{\subsection{#2 (#3)}}{}
\newenvironment{thought}{\begin{quote}}{\end{quote}}
\newenvironment{toolout}{}{}
\newcommand{\tstep}[1]{\paragraph{#1.}}
\newcommand{\tdelta}[3]{#1 #2 to #3}
\newcommand{\outcome}[3]{#1; #2; #3.}
""" + s[b:]
        s = re.sub(r"\[style=trace[^\]]*\]", "", s)
    (out / f.name).write_text(s.replace("\\input{sections/", "\\input{review/pandoc-src/sections/"))
m = (paper / "main.tex").read_text()
macros = "\n".join(l for l in m.splitlines() if l.startswith("\\newcommand"))
body = m[m.index("\\begin{document}"):].replace("\\input{sections/", "\\input{review/pandoc-src/sections/")
(paper / "review/pandoc-src/main.tex").write_text("\\documentclass{article}\n" + macros + "\n" + body)
md = subprocess.run(["pandoc", "review/pandoc-src/main.tex", "-f", "latex", "-t", "gfm", "--wrap=none",
                     "--citeproc", "--bibliography=references.bib"], cwd=paper, capture_output=True, text=True, check=True).stdout
abstract = subprocess.run(["pandoc", "-f", "latex", "-t", "gfm", "--wrap=none"], input=macros + "\n" + (paper / "sections/abstract.tex").read_text()
                          .replace("\\begin{abstract}", "").replace("\\end{abstract}", ""), capture_output=True, text=True, check=True).stdout
title = re.search(r"\\title\{(.*)\}", m).group(1).replace("\\\\", " ")
target = paper / "review" / f"{sys.argv[1]}.md"
target.write_text(f"# {title}\n\n## Abstract\n\n{abstract}\n{md}")
print(target)
