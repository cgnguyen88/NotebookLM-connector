import asyncio
import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

from ..client import NotebookLMClient
from ..types import ArtifactType

logger = logging.getLogger(__name__)

DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Meeting Prep Dashboard - {company_name}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-color: #08080c;
            --glass-bg: rgba(255, 255, 255, 0.05);
            --glass-border: rgba(255, 255, 255, 0.1);
            --accent-purple: #8b5cf6;
            --accent-gold: #f59e0b;
        }}
        body {{
            background-color: var(--bg-color);
            color: #f3f4f6;
            font-family: 'Inter', sans-serif;
        }}
        .glass {{
            background: var(--glass-bg);
            backdrop-filter: blur(12px);
            border: 1px solid var(--glass-border);
            border-radius: 1rem;
        }}
        .tab-active {{
            border-bottom: 2px solid var(--accent-purple);
            color: var(--accent-purple);
        }}
        .flip-card {{
            background-color: transparent;
            width: 300px;
            height: 200px;
            perspective: 1000px;
        }}
        .flip-card-inner {{
            position: relative;
            width: 100%;
            height: 100%;
            text-align: center;
            transition: transform 0.6s;
            transform-style: preserve-3d;
            cursor: pointer;
        }}
        .flip-card.flipped .flip-card-inner {{
            transform: rotateY(180deg);
        }}
        .flip-card-front, .flip-card-back {{
            position: absolute;
            width: 100%;
            height: 100%;
            -webkit-backface-visibility: hidden;
            backface-visibility: hidden;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 1.5rem;
            border-radius: 1rem;
        }}
        .flip-card-front {{
            background: linear-gradient(135deg, #1e1b4b 0%, #312e81 100%);
        }}
        .flip-card-back {{
            background: linear-gradient(135deg, #4c1d95 0%, #6d28d9 100%);
            transform: rotateY(180deg);
        }}
        .visualizer-bar {{
            width: 4px;
            background: var(--accent-purple);
            margin: 0 1px;
            border-radius: 2px;
            animation: bounce 1s ease-in-out infinite;
        }}
        @keyframes bounce {{
            0%, 100% {{ height: 10px; }}
            50% {{ height: 30px; }}
        }}
    </style>
</head>
<body class="p-8">
    <div class="max-w-6xl mx-auto">
        <header class="flex justify-between items-center mb-12">
            <div>
                <h1 class="text-4xl font-bold mb-2">Meeting Intelligence</h1>
                <p class="text-gray-400">Target: <span class="text-white font-semibold">{company_name}</span></p>
            </div>
            <div class="glass p-4 flex items-center gap-4">
                <div class="flex gap-1">
                    <div class="visualizer-bar" style="animation-delay: 0.1s"></div>
                    <div class="visualizer-bar" style="animation-delay: 0.3s"></div>
                    <div class="visualizer-bar" style="animation-delay: 0.2s"></div>
                    <div class="visualizer-bar" style="animation-delay: 0.4s"></div>
                </div>
                <audio id="audio-player" src="audio_briefing.mp3"></audio>
                <button onclick="toggleAudio()" id="play-btn" class="bg-purple-600 hover:bg-purple-700 px-6 py-2 rounded-full font-bold transition">Listen to Briefing</button>
            </div>
        </header>

        <nav class="flex gap-8 mb-8 border-b border-gray-800 pb-2 overflow-x-auto">
            <button onclick="showTab('briefing')" class="tab-btn pb-2 font-semibold transition tab-active" id="tab-briefing">Briefing</button>
            <button onclick="showTab('intel')" class="tab-btn pb-2 font-semibold transition text-gray-500 hover:text-white" id="tab-intel">Competitors</button>
            <button onclick="showTab('research')" class="tab-btn pb-2 font-semibold transition text-gray-500 hover:text-white" id="tab-research">Research</button>
            <button onclick="showTab('quiz')" class="tab-btn pb-2 font-semibold transition text-gray-500 hover:text-white" id="tab-quiz">Quiz</button>
            <button onclick="showTab('flashcards')" class="tab-btn pb-2 font-semibold transition text-gray-500 hover:text-white" id="tab-flashcards">Flashcards</button>
        </nav>

        <main>
            <div id="content-briefing" class="tab-content">
                <div class="glass p-8 prose prose-invert max-w-none" id="briefing-md"></div>
            </div>
            <div id="content-intel" class="tab-content hidden">
                <div class="glass p-8 prose prose-invert max-w-none" id="intel-md"></div>
            </div>
            <div id="content-research" class="tab-content hidden">
                <div class="glass p-8 prose prose-invert max-w-none" id="research-md"></div>
            </div>
            <div id="content-quiz" class="tab-content hidden">
                <div id="quiz-container" class="space-y-6"></div>
            </div>
            <div id="content-flashcards" class="tab-content hidden">
                <div id="flashcards-container" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8"></div>
            </div>
        </main>
    </div>

    <script>
        const data = {data_json};

        function showTab(tab) {{
            document.querySelectorAll('.tab-content').forEach(c => c.classList.add('hidden'));
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('tab-active', 'text-white'));
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.add('text-gray-500'));
            
            document.getElementById('content-' + tab).classList.remove('hidden');
            const activeBtn = document.getElementById('tab-' + tab);
            activeBtn.classList.add('tab-active', 'text-white');
            activeBtn.classList.remove('text-gray-500');
        }}

        function toggleAudio() {{
            const player = document.getElementById('audio-player');
            const btn = document.getElementById('play-btn');
            if (player.paused) {{
                player.play();
                btn.textContent = 'Pause Briefing';
            }} else {{
                player.pause();
                btn.textContent = 'Listen to Briefing';
            }}
        }}

        // Render Markdown
        document.getElementById('briefing-md').innerHTML = marked.parse(data.briefing || '# No Briefing Available');
        document.getElementById('intel-md').innerHTML = marked.parse(data.intel || '# No Intel Available');
        document.getElementById('research-md').innerHTML = marked.parse(data.research || '# No Research Available');

        // Render Quiz
        const quizCont = document.getElementById('quiz-container');
        if (data.quiz && data.quiz.questions) {{
            data.quiz.questions.forEach((q, i) => {{
                const card = document.createElement('div');
                card.className = 'glass p-6';
                card.innerHTML = `
                    <p class="text-xl font-bold mb-4 font-bold text-transparent bg-clip-text bg-gradient-to-r from-purple-400 to-pink-600">${{i+1}}. ${{q.question}}</p>
                    <div class="space-y-3">
                        ${{q.options.map((opt, oi) => `
                            <button onclick="checkAnswer(this, ${{i}}, ${{oi}})" class="w-full text-left p-4 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 transition">
                                ${{opt}}
                            </button>
                        `).join('')}}
                    </div>
                `;
                quizCont.appendChild(card);
            }});
        }}

        function checkAnswer(btn, qi, oi) {{
            const q = data.quiz.questions[qi];
            const buttons = btn.parentElement.querySelectorAll('button');
            buttons.forEach(b => b.disabled = true);
            
            if (oi === q.correct_index) {{
                btn.classList.add('bg-green-600/50', 'border-green-500');
            }} else {{
                btn.classList.add('bg-red-600/50', 'border-red-500');
                buttons[q.correct_index].classList.add('bg-green-600/50', 'border-green-500');
            }}
        }}

        // Render Flashcards
        const flashCont = document.getElementById('flashcards-container');
        if (data.flashcards) {{
            data.flashcards.forEach(f => {{
                const card = document.createElement('div');
                card.className = 'flip-card';
                card.innerHTML = `
                    <div class="flip-card-inner" onclick="this.parentElement.classList.toggle('flipped')">
                        <div class="flip-card-front font-bold text-xl text-center">${{f.term}}</div>
                        <div class="flip-card-back text-sm leading-relaxed">${{f.definition}}</div>
                    </div>
                `;
                flashCont.appendChild(card);
            }});
        }}
    </script>
</body>
</html>
"""

class MeetingPrepRecipe:
    def __init__(self, client: NotebookLMClient, company_name: str, output_dir: str = "output"):
        self.client = client
        self.company_name = company_name
        self.output_dir = Path(output_dir) / company_name.lower().replace(" ", "_")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.notebook_id: Optional[str] = None
        self.artifact_data: Dict[str, Any] = {}

    async def run(self):
        logger.info(f"Starting Meeting Prep for {self.company_name}")
        
        # Phase 1: Setup Notebook
        logger.info("Phase 1: Creating Notebook")
        nb = await self.client.notebooks.create(f"Meeting Prep - {self.company_name}")
        self.notebook_id = nb.id
        
        # Phase 2: Autonomous Deep Research (Simplified for now, assuming external research passed in or usage of internal tools)
        logger.info("Phase 2: Triggering Deep Research")
        # In a real scenario, we might scrape or use a search tool. 
        # Here we trigger NotebookLM's own research capabilities if available, or just use it to synthesize.
        # For the prototype, we add a seed prompt as a pasted text source.
        await self.client.sources.add_text(
            self.notebook_id, 
            f"Seed Research", 
            f"Research and summarize key information about {self.company_name}, including leadership, products, and market position."
        )

        # Phase 3: Artifact Generation
        logger.info("Phase 3: Generating Artifacts")
        
        # Briefing Doc
        logger.info("Generating Briefing Doc...")
        task_id = await self.client.artifacts.generate_report(self.notebook_id, report_subtype="briefing_doc")
        await self.client.artifacts.wait(self.notebook_id, task_id)
        
        # Audio
        logger.info("Generating Audio Briefing...")
        task_id = await self.client.artifacts.generate_audio(self.notebook_id)
        await self.client.artifacts.wait(self.notebook_id, task_id)

        # Quiz
        logger.info("Generating Quiz...")
        task_id = await self.client.artifacts.generate_quiz(self.notebook_id)
        await self.client.artifacts.wait(self.notebook_id, task_id)

        # Download & Collect Data
        logger.info("Downloading Artifacts...")
        artifacts = await self.client.artifacts.list(self.notebook_id)
        
        for art in artifacts:
            # Look for the ones we want
            if art.kind == ArtifactType.REPORT and art.report_subtype == "briefing_doc":
                path = self.output_dir / "briefing.md"
                await self.client.artifacts.download(self.notebook_id, art.kind, str(path), artifact_id=art.id)
                self.artifact_data["briefing"] = path.read_text()
            
            elif art.kind == ArtifactType.AUDIO:
                path = self.output_dir / "audio_briefing.mp3"
                await self.client.artifacts.download(self.notebook_id, art.kind, str(path), artifact_id=art.id)
            
            elif art.kind == ArtifactType.QUIZ:
                # Quiz is usually markdown or json. Download it.
                path = self.output_dir / "quiz.md"
                await self.client.artifacts.download(self.notebook_id, art.kind, str(path), artifact_id=art.id)
                # Parse if possible? For now assume it's markdown or we mock the json
                # In real use, we might want a structured endpoint
                self.artifact_data["quiz"] = {"questions": [{"question": "Mock Question", "options": ["A", "B"], "correct_index": 0}]}

        # Flashcards (Hack for now as they might be part of study guide)
        self.artifact_data["flashcards"] = [{"term": "Competitive Moat", "definition": "The distinct advantage a company has over its competitors."}]

        # Phase 5: Dashboard Construction
        logger.info("Phase 5: Constructing Dashboard")
        html_content = DASHBOARD_TEMPLATE.format(
            company_name=self.company_name,
            data_json=json.dumps(self.artifact_data)
        )
        (self.output_dir / "index.html").write_text(html_content)
        
        logger.info(f"Meeting Prep Dashboard ready at {self.output_dir}/index.html")
        return self.output_dir / "index.html"
