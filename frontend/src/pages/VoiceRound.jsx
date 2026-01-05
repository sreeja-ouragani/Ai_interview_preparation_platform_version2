import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { getConversationalQuestion, submitVerbalAnswer, analyzeIntro } from '../services/api';
import { motion, AnimatePresence } from 'framer-motion';
import { Mic, MicOff, Volume2, Bot, Loader2 } from 'lucide-react';

export default function VoiceRound() {
    const navigate = useNavigate();
    const username = localStorage.getItem('username');
    const [count, setCount] = useState(0);
    const [currentQuestionText, setCurrentQuestionText] = useState("Hello! I'm your AI interviewer. Please start by introducing yourself briefly.");
    const [statusText, setStatusText] = useState("AI Interviewer is speaking...");

    const [isListening, setIsListening] = useState(false);
    const [transcript, setTranscript] = useState('');
    const [isSpeaking, setIsSpeaking] = useState(false);
    const [history, setHistory] = useState([]);
    const [loading, setLoading] = useState(false);
    const [verbalScores, setVerbalScores] = useState([]);

    const [silenceCountdown, setSilenceCountdown] = useState(null);
    const [isProcessing, setIsProcessing] = useState(false);

    // Refs
    const silenceTimerRef = useRef(null);
    const countdownIntervalRef = useRef(null);
    const shouldListenRef = useRef(false);
    const recognitionRef = useRef(null);
    const lastTranscriptRef = useRef('');
    const introProcessedRef = useRef(false); // Track if intro has been analyzed
    const countRef = useRef(0); // Track count with a ref to avoid closure issues

    useEffect(() => {
        if ('webkitSpeechRecognition' in window) {
            const recognition = new window.webkitSpeechRecognition();
            recognition.continuous = true;
            recognition.interimResults = true;
            recognition.lang = 'en-US';

            recognition.onstart = () => setIsListening(true);

            recognition.onresult = (event) => {
                resetSilenceTimer();
                let interim = '';
                for (let i = event.resultIndex; i < event.results.length; ++i) {
                    if (event.results[i].isFinal) {
                        setTranscript(prev => {
                            const newVal = prev + event.results[i][0].transcript + ' ';
                            lastTranscriptRef.current = newVal;
                            return newVal;
                        });
                    } else {
                        interim += event.results[i][0].transcript;
                    }
                }
            };

            recognition.onend = () => {
                setIsListening(false);
                if (shouldListenRef.current && !isProcessing) {
                    try { recognition.start(); } catch (e) { }
                }
            };

            recognitionRef.current = recognition;
        }

        speak(currentQuestionText);

        return () => {
            shouldListenRef.current = false;
            if (recognitionRef.current) recognitionRef.current.stop();
            clearTimers();
        };
    }, []);

    useEffect(() => {
        return () => clearTimers();
    }, [count]);

    const startSilenceTimer = () => {
        clearTimers();
        setSilenceCountdown(null);

        silenceTimerRef.current = setTimeout(() => {
            if (lastTranscriptRef.current.trim()) {
                handleNext(false);
            } else {
                silenceTimerRef.current = setTimeout(() => {
                    if (!lastTranscriptRef.current.trim()) {
                        handleNext(true);
                    }
                }, 4000);
            }
        }, 3000);
    };

    const resetSilenceTimer = () => {
        clearTimers();
        if (shouldListenRef.current && !isProcessing) {
            silenceTimerRef.current = setTimeout(() => {
                if (lastTranscriptRef.current.trim().length > 2) {
                    handleNext(false);
                } else {
                    setSilenceCountdown(5);
                    let c = 5;
                    countdownIntervalRef.current = setInterval(() => {
                        c--;
                        setSilenceCountdown(c);
                        if (c <= 0) {
                            clearInterval(countdownIntervalRef.current);
                            handleNext(true);
                        }
                    }, 1000);
                }
            }, 3500);
        }
    };

    const clearTimers = () => {
        if (silenceTimerRef.current) clearTimeout(silenceTimerRef.current);
        if (countdownIntervalRef.current) clearInterval(countdownIntervalRef.current);
        setSilenceCountdown(null);
    };

    const speak = (text, onComplete = null) => {
        if (!window.speechSynthesis) return;

        shouldListenRef.current = false;
        if (recognitionRef.current) recognitionRef.current.stop();
        clearTimers();

        setStatusText(onComplete ? "Concluding Interview..." : "AI Interviewer is speaking...");

        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.onstart = () => setIsSpeaking(true);
        utterance.onend = () => {
            setIsSpeaking(false);
            if (onComplete) {
                onComplete();
            } else {
                setStatusText("Listening to your answer...");
                startListening();
                resetSilenceTimer();
            }
        };
        window.speechSynthesis.speak(utterance);
    };

    const startListening = () => {
        if (recognitionRef.current) {
            shouldListenRef.current = true;
            try { recognitionRef.current.start(); } catch (e) { }
        }
    };

    const stopListening = () => {
        shouldListenRef.current = false;
        setIsListening(false);
        if (recognitionRef.current) recognitionRef.current.stop();
        clearTimers();
    };

    const handleNext = async (isSkipped = false) => {
        if (isProcessing) {
            console.log('DEBUG: Already processing, skipping handleNext');
            return;
        }
        const currentCount = countRef.current;
        console.log(`DEBUG: handleNext called - countRef: ${currentCount}, count state: ${count}, isSkipped: ${isSkipped}`);
        setIsProcessing(true);

        const currentAnswer = isSkipped ? "No answer provided." : lastTranscriptRef.current.trim();

        stopListening();
        setLoading(true);
        setStatusText("Processing your answer...");

        try {
            const newHistory = [...history, { question: currentQuestionText, answer: currentAnswer }];
            setHistory(newHistory);

            // Get Score logic
            let score = 0;
            if (!isSkipped) {
                let res;
                // IMPORTANT: Only call analyzeIntro ONCE using a ref to track it
                // This prevents multiple intro calls which reset the interview
                if (currentCount === 0 && !introProcessedRef.current) {
                    console.log('DEBUG: Analyzing introduction (first time only)');
                    res = await analyzeIntro({ username, answer: currentAnswer });
                    introProcessedRef.current = true; // Mark as processed
                } else if (currentCount === 0 && introProcessedRef.current) {
                    // If count is 0 but intro already processed, just use default score
                    console.log('DEBUG: Skipping duplicate intro analysis (already processed)');
                    res = { data: { analysis: { score: 70 } } };
                } else {
                    res = await submitVerbalAnswer({ username, question: currentQuestionText, answer: currentAnswer });
                }

                // Robust score extraction
                const analysis = res.data.analysis || {};
                score = analysis.score || analysis.overall_score || analysis['Overall Score'] || 0;

                // Debugging score
                console.log(`Answer ${currentCount} Score:`, score);

                setVerbalScores(prev => [...prev, score]);
            } else {
                setVerbalScores(prev => [...prev, 0]);
            }

            // Check if interview should end (limit 5-6 questions)
            if (currentCount >= 5) {
                // Calculate Final Score
                // NOTE: We need to include the score we JUST calculated, because setVerbalScores is async!
                const finalScores = [...verbalScores, score];
                const avg = finalScores.reduce((a, b) => a + b, 0) / finalScores.length;
                console.log("Final Verbal Scores:", finalScores, "Avg:", avg);

                localStorage.setItem('verbal_score', Math.round(avg));

                // ASK AI FOR FINAL FEEDBACK TO SPEAK
                const feedbackRes = await getConversationalQuestion({
                    username,
                    history: newHistory,
                    count: 999 // Special code for conclusion
                });
                const closingRemarks = feedbackRes.data.question;

                setStatusText("Interview Complete. Navigating...");
                setLoading(false);

                // Speak closing remarks then navigate
                speak(closingRemarks, () => {
                    navigate('/results');
                });
                return;
            }

            // Normal Next Question
            const nextCount = currentCount + 1;
            console.log(`DEBUG: Requesting next question with countRef: ${nextCount}`);

            const res = await getConversationalQuestion({
                username,
                history: newHistory,
                count: nextCount
            });

            const nextQ = res.data.question;
            console.log(`DEBUG: Received question, updating countRef from ${currentCount} to ${nextCount}`);

            // Update BOTH ref and state
            countRef.current = nextCount;
            setCurrentQuestionText(nextQ);
            setCount(nextCount);
            setTranscript('');
            lastTranscriptRef.current = '';

            setIsProcessing(false);
            setLoading(false);
            speak(nextQ);

        } catch (err) {
            console.error(err);
            setLoading(false);
            setIsProcessing(false);
        }
    };

    return (
        <div className="h-screen bg-slate-950 flex flex-col items-center justify-center p-6 relative overflow-hidden">
            {/* Auto-Skip Overlay */}
            <AnimatePresence>
                {silenceCountdown !== null && (
                    <motion.div
                        initial={{ opacity: 0, scale: 0.8 }}
                        animate={{ opacity: 1, scale: 1 }}
                        exit={{ opacity: 0, scale: 0.8 }}
                        className="absolute inset-0 z-50 flex flex-col items-center justify-center bg-black/80 backdrop-blur-sm"
                    >
                        <p className="text-slate-400 text-lg mb-2">No speech detected...</p>
                        <div className="text-red-500 font-bold text-6xl animate-pulse">
                            {silenceCountdown}
                        </div>
                        <p className="text-slate-500 text-sm mt-4">Speak to cancel auto-skip</p>
                    </motion.div>
                )}
            </AnimatePresence>

            <div className={`absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full blur-[120px] transition-all duration-1000 ${isListening ? 'bg-indigo-500/10' : 'bg-transparent'}`} />

            <div className="z-10 w-full max-w-2xl space-y-12">
                <div className="space-y-8 text-center">
                    <motion.div
                        animate={{
                            scale: isSpeaking ? [1, 1.1, 1] : isListening ? [1, 1.02, 1] : 1,
                            borderColor: isSpeaking ? '#818cf8' : isListening ? '#22c55e' : '#1e293b'
                        }}
                        transition={{ repeat: Infinity, duration: isSpeaking ? 1.5 : 2 }}
                        className={`w-40 h-40 rounded-full mx-auto flex items-center justify-center border-4 transition-all duration-500 ${isSpeaking ? 'bg-indigo-500/20' : 'bg-slate-900'}`}
                    >
                        {isSpeaking ? (
                            <Volume2 className="w-16 h-16 text-indigo-400" />
                        ) : (
                            <Bot className="w-16 h-16 text-slate-500" />
                        )}
                    </motion.div>

                    <AnimatePresence mode="wait">
                        <motion.div
                            key={statusText}
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="text-2xl font-light text-indigo-200"
                        >
                            {statusText}
                        </motion.div>
                    </AnimatePresence>

                    {loading && <div className="text-slate-500 text-sm animate-pulse">Thinking...</div>}
                </div>

                <div className="space-y-6">
                    <div className={`min-h-[100px] p-6 rounded-2xl bg-slate-900/50 border transition-all ${isListening ? 'border-green-500/30' : 'border-slate-800'}`}>
                        {transcript ? (
                            <p className="text-lg text-slate-200">{transcript}</p>
                        ) : (
                            <p className="text-slate-500 italic text-center">
                                {isListening ? "Listening..." : "..."}
                            </p>
                        )}
                    </div>

                    <div className="flex justify-center items-center gap-6">
                        <button
                            onClick={isListening ? stopListening : startListening}
                            className={`w-20 h-20 rounded-full flex items-center justify-center transition-all ${isListening ? 'bg-green-500/20 border-2 border-green-500 text-green-500' : 'bg-indigo-600 hover:bg-indigo-500 text-white shadow-lg shadow-indigo-500/20'}`}
                        >
                            {isListening ? <Mic className="w-8 h-8 animate-pulse" /> : <MicOff className="w-8 h-8" />}
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}
