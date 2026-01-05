import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import Editor from '@monaco-editor/react';
import { getCodingProblem, runCode, submitCode } from '../services/api';
import { motion } from 'framer-motion';
import { Play, Send, Code, Terminal, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';

export default function CodingRound() {
    const navigate = useNavigate();
    const username = localStorage.getItem('username');
    const [problems, setProblems] = useState([]);
    const [currentProblemIndex, setCurrentProblemIndex] = useState(0);
    const [scores, setScores] = useState([]);
    const [problem, setProblem] = useState(null);

    const [language, setLanguage] = useState('python');
    const [code, setCode] = useState('');
    const [output, setOutput] = useState('');
    const [running, setRunning] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [results, setResults] = useState(null);

    const languages = [
        { id: 'python', name: 'Python' },
        { id: 'java', name: 'Java' },
        { id: 'cpp', name: 'C++' },
        { id: 'c', name: 'C' }
    ];

    useEffect(() => {
        const fetchProblems = async () => {
            try {
                const res = await getCodingProblem();
                // The endpoint returns { problems: [...], total: X }
                if (res.data.problems && res.data.problems.length > 0) {
                    // Take top 2 problems
                    const selectedProblems = res.data.problems.slice(0, 2);
                    setProblems(selectedProblems);
                    const p = selectedProblems[0];
                    setProblem(p);
                    // Only set template if it exists, otherwise default
                    setCode(p.template || '');
                }
            } catch (err) {
                console.error("Coding Load Error:", err);
            }
        };
        fetchProblems();
    }, []);

    const handleRun = async () => {
        setRunning(true);
        setOutput('Executing...');
        setResults(null);
        try {
            const res = await runCode({
                code,
                problem_id: problem.id,
                language
            });
            // res.data format: { result: { results: [...], passed: X, failed: Y, score: Z }, ... }
            const executionResult = res.data.result;
            if (executionResult.error) {
                setOutput(executionResult.error);
                setResults(null);
            } else {
                setOutput(`Execution complete: ${executionResult.passed} passed, ${executionResult.failed} failed.`);
                setResults(executionResult.results);
            }
        } catch (err) {
            setOutput('Error connecting to code executor.');
        }
        setRunning(false);
    };

    const handleSubmit = async () => {
        setSubmitting(true);
        try {
            const res = await submitCode({
                username,
                code,
                problem_id: problem.id,
                language
            });

            // The score is inside res.data.result.score
            const currentScore = res.data.result?.score || 0;
            const updatedScores = [...scores, currentScore];
            setScores(updatedScores);

            if (currentProblemIndex < problems.length - 1) {
                // Move to next problem
                const nextIndex = currentProblemIndex + 1;
                setCurrentProblemIndex(nextIndex);
                const nextProblem = problems[nextIndex];

                setProblem(nextProblem);
                setCode(nextProblem.template || '');
                setResults(null);
                setOutput('');

                // Show a small toast or alert? For now just transition
                alert(`Problem 1 Submitted! Score: ${currentScore}%\nMoving to Problem 2...`);
            } else {
                // Finish Round
                const totalScore = updatedScores.reduce((a, b) => a + b, 0);
                const avgScore = Math.round(totalScore / updatedScores.length);

                localStorage.setItem('coding_score', avgScore);
                alert(`All Problems Submitted!\nFinal Coding Score: ${avgScore}%\nProceeding to Verbal Round...`);
                navigate('/voice');
            }
        } catch (err) {
            console.error("Submission Error:", err);
            alert('Submission failed. Check console for details.');
        }
        setSubmitting(false);
    };

    if (!problem) return (
        <div className="h-screen flex items-center justify-center bg-slate-950">
            <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
        </div>
    );

    return (
        <div className="h-screen flex flex-col bg-slate-950 text-slate-100 overflow-hidden">
            {/* Navbar */}
            <div className="h-16 border-b border-slate-800 flex items-center justify-between px-6 bg-slate-900/30 backdrop-blur-md shrink-0">
                <div className="flex items-center gap-3">
                    <div className="w-8 h-8 bg-indigo-500/10 rounded-lg flex items-center justify-center text-indigo-400">
                        <Code className="w-5 h-5" />
                    </div>
                    <span className="font-semibold text-lg">
                        Coding Assessment {problems.length > 0 && `(Problem ${currentProblemIndex + 1} of ${problems.length})`}
                    </span>
                </div>
                <div className="flex items-center gap-4">
                    {/* Language Selector */}
                    <div className="relative">
                        <select
                            value={language}
                            onChange={(e) => setLanguage(e.target.value)}
                            className="appearance-none bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg focus:ring-indigo-500 focus:border-indigo-500 block w-full p-2.5 pr-8"
                        >
                            {languages.map(lang => (
                                <option key={lang.id} value={lang.id}>{lang.name}</option>
                            ))}
                        </select>
                        <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-400">
                            <svg className="fill-current h-4 w-4" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="M9.293 12.95l.707.707L15.657 8l-1.414-1.414L10 10.828 5.757 6.586 4.343 8z" /></svg>
                        </div>
                    </div>

                    <div className="flex items-center gap-3">
                        <button
                            onClick={handleRun}
                            disabled={running || submitting}
                            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm font-medium transition-all disabled:opacity-50"
                        >
                            {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                            Run Code
                        </button>
                        <button
                            onClick={handleSubmit}
                            disabled={submitting}
                            className="flex items-center gap-2 px-6 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-bold transition-all disabled:opacity-50"
                        >
                            {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                            Submit Solution
                        </button>
                    </div>
                </div>
            </div>

            <div className="flex flex-1 min-h-0">
                {/* Sidebar: Problem Description */}
                <div className="w-1/3 border-r border-slate-800 p-6 overflow-y-auto bg-slate-900/10">
                    <div className="space-y-6">
                        <div>
                            <span className="px-2 py-0.5 rounded-md bg-indigo-500/10 text-indigo-400 text-xs font-bold uppercase tracking-wider border border-indigo-500/20">
                                {problem.difficulty}
                            </span>
                            <h1 className="text-2xl font-bold mt-2">{problem.title}</h1>
                        </div>

                        <div className="prose prose-invert text-slate-400 max-w-none">
                            <p className="whitespace-pre-wrap">{problem.description}</p>
                        </div>

                        <div className="space-y-4">
                            <h3 className="font-semibold text-slate-200">Examples</h3>
                            {problem.examples?.map((ex, i) => (
                                <div key={i} className="bg-slate-900/50 border border-slate-800 p-4 rounded-xl space-y-2">
                                    <div className="text-xs text-slate-500 uppercase font-bold">Input</div>
                                    <code className="text-indigo-300">{ex.input}</code>
                                    <div className="text-xs text-slate-500 uppercase font-bold">Output</div>
                                    <code className="text-emerald-400">{ex.output}</code>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>

                {/* Main Content: Editor & Terminal */}
                <div className="flex-1 flex flex-col min-w-0 bg-[#1e1e1e]">
                    <div className="flex-1 min-h-0">
                        <Editor
                            height="100%"
                            language={language}
                            theme="vs-dark"
                            value={code}
                            onChange={setCode}
                            options={{
                                fontSize: 14,
                                minimap: { enabled: false },
                                scrollBeyondLastLine: false,
                                automaticLayout: true,
                                padding: { top: 20 }
                            }}
                        />
                    </div>

                    {/* Terminal / Output */}
                    <div className="h-1/3 border-t border-slate-800 flex flex-col shrink-0 bg-[#0f1117]">
                        <div className="h-10 border-b border-slate-800 flex items-center px-4 gap-2 bg-slate-900/50">
                            <Terminal className="w-4 h-4 text-slate-500" />
                            <span className="text-xs font-bold uppercase tracking-widest text-slate-400">Terminal</span>
                        </div>
                        <div className="flex-1 overflow-y-auto p-4 font-mono text-sm">
                            {results ? (
                                <div className="space-y-2">
                                    {results.map((res, i) => (
                                        <div key={i} className="flex items-center gap-3 p-2 rounded bg-slate-800/30">
                                            {res.passed ? <CheckCircle className="w-4 h-4 text-emerald-500" /> : <AlertCircle className="w-4 h-4 text-red-500" />}
                                            <span className="text-slate-300">Test Case {i + 1}:</span>
                                            <span className={res.passed ? 'text-emerald-400' : 'text-red-400'}>
                                                {res.passed ? 'PASSED' : `FAILED (Expected "${res.expected_output}", got "${res.actual_output}")`}
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <pre className="text-slate-400">{output || 'No output yet. Run your code to see results.'}</pre>
                            )}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
