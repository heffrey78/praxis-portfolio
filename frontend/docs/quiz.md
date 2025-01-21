# Quiz Functionality Overview

This document describes how quiz functionality is implemented in the project, which files are involved, and how they work together. It also outlines user stories (the “golden path”) and shows you how to update the logic so that retaking a quiz will reset that chapter’s progress.

## Files & Responsibilities

1. **`src/hooks/useQuiz.ts`**  
   - **Purpose**: Contains state management logic for the quiz:
     - Tracks which chapter is selected
     - Tracks current question
     - Stores and updates overall quiz progress (e.g., total correct, completed questions)
     - Exports methods like `handleAnswer`, `selectChapter`, `resetProgress`, etc.
   - **Key Points**:
     - Each call to `handleAnswer` increments `completedQuestions` and, if correct, `correctAnswers`.

2. **`src/components/quiz/QuizContainer.tsx`**  
   - **Purpose**: Renders the overall quiz interface.  
   - **Responsibilities**:
     - Receives a list of all quiz questions
     - Groups them by chapter
     - Allows the user to select a chapter, answer questions, move to next question, etc.
     - Calls `useQuiz` hooks for storing and updating quiz state.

3. **`src/components/quiz/ChapterList.tsx`**  
   - **Purpose**: Displays the list of chapters (by title) along with a progress bar and stats for each chapter.
   - **Responsibilities**:
     - Shows how many questions are in each chapter
     - Shows how many have been completed and how many correct
     - Allows user to click a chapter to start or continue that chapter’s quiz

4. **`src/hooks/useQuizNavigation.ts`**  
   - **Purpose**: Handles reading/writing the current question number and chapter from the URL’s query params (if you use that approach).
   - **Not directly** tied to how progress is stored. Mostly it’s about navigation between chapters/questions.

5. **`src/components/quiz/QuizQuestion.tsx`**  
   - **Purpose**: Renders an individual question (multiple-choice or free-response).
   - **Responsibilities**:
     - Calls `onAnswer(...)` or `handleAnswer(...)` to pass user’s answer back to the quiz logic
     - Displays correct/incorrect feedback

## Typical (“Golden Path”) User Stories

Below are the main user stories that demonstrate the intended quiz flow:

1. **User Views Chapters**  
   - **Given** the user opens the Quiz page  
   - **When** the quiz data loads,  
   - **Then** the user sees a list of chapters with their titles and progress bars.

2. **User Starts an Unfinished Chapter**  
   - **Given** a chapter is incomplete,  
   - **When** the user clicks on the chapter,  
   - **Then** they go directly to that chapter’s first (or next) question.

3. **User Answers Questions**  
   - **Given** the user is on a multiple-choice or free-response question,  
   - **When** they submit an answer,  
   - **Then** the quiz logic updates progress and indicates correct/incorrect feedback.

4. **User Completes a Chapter**  
   - **Given** the user finishes the last question,  
   - **Then** the summary shows 100% progress (assuming all questions are answered).

5. **User Retakes a Finished Chapter** (Proposed New Behavior)  
   - **Given** the user clicks a chapter that is already 100% complete,  
   - **When** they confirm they want to retake,  
   - **Then** all progress for that chapter is reset to 0, and they begin again at question #1.
