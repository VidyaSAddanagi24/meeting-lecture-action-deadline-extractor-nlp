import { useEffect, useState } from "react";
import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Shuffle,
  RotateCcw,
} from "lucide-react";

export default function StudyTools({ flashcards = [], quiz = [] }) {
  const [activeTab, setActiveTab] = useState("flashcards");

  // Flashcard state
  const [cards, setCards] = useState(() => flashcards.slice());
  const [cardIndex, setCardIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);

  // Quiz state
  const [quizIndex, setQuizIndex] = useState(0);
  const [score, setScore] = useState(0);
  const [selectedOption, setSelectedOption] = useState(null);

  useEffect(() => {
    setCards(flashcards.slice());
    setCardIndex(0);
    setFlipped(false);
  }, [flashcards]);

  useEffect(() => {
    setQuizIndex(0);
    setScore(0);
    setSelectedOption(null);
  }, [quiz]);

  if (!flashcards || flashcards.length === 0) return null;

  const currentCard = cards[cardIndex];
  const currentQuestion = quiz[quizIndex];
  const quizFinished = quiz.length > 0 && quizIndex >= quiz.length;

  function prevCard() {
    setCardIndex((i) => (i - 1 + cards.length) % cards.length);
    setFlipped(false);
  }

  function nextCard() {
    setCardIndex((i) => (i + 1) % cards.length);
    setFlipped(false);
  }

  function shuffleCards() {
    const copy = cards.slice();
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    setCards(copy);
    setCardIndex(0);
    setFlipped(false);
  }

  function handleOptionClick(optIdx) {
    if (selectedOption !== null) return;
    setSelectedOption(optIdx);
    if (optIdx === currentQuestion.answer) {
      setScore((s) => s + 1);
    }
  }

  function nextQuestion() {
    setQuizIndex((i) => i + 1);
    setSelectedOption(null);
  }

  function restartQuiz() {
    setQuizIndex(0);
    setScore(0);
    setSelectedOption(null);
  }

  return (
    <section
      id="study"
      aria-labelledby="study-heading"
      onKeyDown={(e) => {
        if (activeTab !== "flashcards") return;
        if (e.key === "ArrowRight") nextCard();
        if (e.key === "ArrowLeft") prevCard();
      }}
      className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300">
            <BookOpen className="h-4.5 w-4.5" />
          </div>
          <h3
            id="study-heading"
            className="text-base font-semibold text-slate-900 dark:text-white"
          >
            Study tools
          </h3>
        </div>

        <div
          role="group"
          aria-label="Study mode"
          className="inline-flex rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-700 dark:bg-slate-800"
        >
          <button
            type="button"
            aria-pressed={activeTab === "flashcards"}
            onClick={() => setActiveTab("flashcards")}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
              activeTab === "flashcards"
                ? "bg-white text-indigo-950 shadow-2xs dark:bg-slate-900 dark:text-white"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
            }`}
          >
            Flashcards ({cards.length})
          </button>
          <button
            type="button"
            aria-pressed={activeTab === "quiz"}
            onClick={() => setActiveTab("quiz")}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
              activeTab === "quiz"
                ? "bg-white text-indigo-950 shadow-2xs dark:bg-slate-900 dark:text-white"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
            }`}
          >
            Quiz ({quiz.length})
          </button>
        </div>
      </div>

      {/* Flashcards Tab */}
      {activeTab === "flashcards" && currentCard && (
        <div className="space-y-4">
          <button
            type="button"
            onClick={() => setFlipped((f) => !f)}
            className={`flex min-h-44 w-full flex-col items-center justify-center rounded-2xl border p-6 text-center transition-all ${
              flipped
                ? "border-violet-300 bg-violet-50/60 dark:border-violet-700/60 dark:bg-violet-950/30"
                : "border-slate-200 bg-slate-50/70 hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-800/50 dark:hover:border-indigo-700"
            }`}
          >
            <span className="mb-2 text-[11px] font-semibold tracking-wider text-violet-700 uppercase dark:text-violet-400">
              {flipped ? "Answer" : "Fill in the blank"}
            </span>
            <span className="max-w-xl text-base font-medium whitespace-pre-line text-slate-900 dark:text-slate-100">
              {flipped
                ? `${currentCard.back}\n\n${currentCard.source}`
                : currentCard.front}
            </span>
          </button>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={prevCard}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Previous
              </button>
              <span
                aria-live="polite"
                className="px-2 text-xs font-semibold text-slate-500 dark:text-slate-400"
              >
                {cardIndex + 1} / {cards.length}
              </span>
              <button
                type="button"
                onClick={nextCard}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>

            <button
              type="button"
              onClick={shuffleCards}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <Shuffle className="h-3.5 w-3.5" />
              Shuffle
            </button>
          </div>

          <p className="text-xs text-slate-500 dark:text-slate-400">
            Click the card to flip it. Use the left and right arrow keys to move
            between cards.
          </p>
        </div>
      )}

      {/* Quiz Tab */}
      {activeTab === "quiz" && (
        <div className="space-y-4">
          {quiz.length === 0 ? (
            <p className="rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-300">
              Not enough key terms in this lecture to build a quiz.
            </p>
          ) : quizFinished ? (
            <div className="space-y-4 rounded-2xl border border-indigo-100 bg-indigo-50/50 p-6 text-center dark:border-indigo-900/50 dark:bg-indigo-950/30">
              <div className="text-xs font-semibold tracking-wider text-indigo-700 uppercase dark:text-violet-400">
                Finished
              </div>
              <div className="text-2xl font-bold text-slate-900 dark:text-white">
                Score: {score} / {quiz.length}
              </div>
              <button
                type="button"
                onClick={restartQuiz}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-950 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-900 dark:bg-indigo-600 dark:hover:bg-indigo-500"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Try again
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Progress Bar */}
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                <div
                  className="h-full rounded-full bg-violet-600 transition-all duration-300"
                  style={{
                    width: `${(Math.min(quizIndex, quiz.length) / quiz.length) * 100}%`,
                  }}
                />
              </div>

              <div className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                Question {quizIndex + 1} of {quiz.length}
              </div>

              <p className="text-sm font-semibold text-slate-900 dark:text-white">
                Which term fills the blank? {currentQuestion.question}
              </p>

              <div className="grid gap-2 sm:grid-cols-2">
                {currentQuestion.options.map((opt, idx) => {
                  const answered = selectedOption !== null;
                  const isCorrect = idx === currentQuestion.answer;
                  const isChosen = idx === selectedOption;

                  let btnClass =
                    "border-slate-200 bg-white text-slate-800 hover:border-indigo-300 hover:bg-indigo-50/40 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:hover:border-violet-500/50";
                  if (answered) {
                    if (isCorrect) {
                      btnClass =
                        "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-200";
                    } else if (isChosen) {
                      btnClass =
                        "border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200";
                    }
                  }

                  return (
                    <button
                      key={idx}
                      type="button"
                      disabled={answered}
                      onClick={() => handleOptionClick(idx)}
                      className={`rounded-xl border px-4 py-3 text-left text-sm font-medium transition-colors ${btnClass}`}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>

              {selectedOption !== null && (
                <div className="space-y-3">
                  <p
                    role="status"
                    aria-live="polite"
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-300"
                  >
                    <strong className="mr-1">
                      {selectedOption === currentQuestion.answer
                        ? "Correct."
                        : "Not quite."}
                    </strong>
                    {currentQuestion.explanation}
                  </p>
                  <button
                    type="button"
                    onClick={nextQuestion}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-950 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-900 dark:bg-indigo-600 dark:hover:bg-indigo-500"
                  >
                    {quizIndex === quiz.length - 1
                      ? "See score"
                      : "Next question"}
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
