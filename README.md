# AI-Driven English Communication Platform

An AI-powered web platform designed to help users improve their English communication skills through interactive conversations, group discussions, and presentation explanation.

> **Note:** This is an academic project developed for the Software Engineering Lab at Rajiv Gandhi University of Knowledge Technologies (RGUKT), Ongole.

## Project Status (December 2026)

I am reviving this academic project: first getting it to run again, then making it more reliable and more useful for learners.

### What was not working in the previous version

- The AI models it used (Groq `llama3-8b-8192`, Google `gemini-1.5-flash`) have been shut down, so AI replies failed.
- `requirements.txt` listed a package that does not install, and left out async support for Flask.
- Group discussion kept using the first topic for later discussions.
- Multiple images on one slide overwrote each other.
- The text-to-speech call was awaited incorrectly.
- API keys were written directly in the code.
- The admin features, accounts, login and profile described or shown in the interface were not implemented.

### What I changed

- Moved to current Groq and Gemini models and the new `google-genai` library.
- Fixed the dependencies and the bugs above, and added clearer error messages.
- Moved API keys and the Flask secret key to a `.env` file.
- Redesigned the interface.
- Made the app safe for several users at once: each user has their own chat history and audio files.
- Added accounts: sign up, log in and log out, with hashed passwords.
- Saved practice per account (text only, never voice recordings) with a history page and full transcripts.
- Added a progress page: sessions, days practised, day streak, a 28-day activity grid and a sentence notebook.
- Added sharper-sentence feedback to both group discussion and voice chat.
- Added deleting individual chats with checkboxes, and deleting an account with all its data.
- Added a Render deployment file (`render.yaml`).

**Testing so far:** sign up, log in and saved history work in my own testing.

### Next

- Password reset by email and limits on repeated login attempts.
- Run user tests with real learners and redesign the flows from what they show.
- Track spoken English over time, clearly labelled as an estimate.

---

## Overview

The **AI-Driven English Communication Platform** provides an interactive environment for practicing English communication and improving fluency, confidence, listening, and comprehension skills.

The platform combines conversational AI, speech processing, and presentation explanation into a single application.

It provides three primary features:

- **Group Discussion** – Simulated discussions with multiple participants to practice conversational fluency and group communication.
- **One-on-One AI Conversation** – Voice-based interaction with an AI assistant using speech-to-text, AI-generated responses, and text-to-speech.
- **Slide Summarizer** – Upload a PowerPoint presentation and generate presentation-style explanations of individual slides to improve comprehension and review efficiency.

The project was developed as part of the **Software Engineering Lab** at Rajiv Gandhi University of Knowledge Technologies, Ongole.

---

## Key Features

### 1. Group Discussion

The Group Discussion module provides a structured discussion environment where users can participate in conversations around a selected topic.

The system:

- Generates a discussion topic.
- Simulates multiple participants.
- Allows the user to contribute to the discussion.
- Generates AI responses from the other participants.
- Provides vocabulary and grammar suggestions for user inputs.
- Maintains the flow of the discussion.

The module is designed to help users improve:

- Conversational fluency
- Vocabulary
- Grammar
- Confidence in group communication

---

### 2. One-on-One AI Conversation

The One-on-One Conversation module enables users to interact with an AI English communication assistant through voice.

The interaction flow includes:

1. User provides voice input.
2. Speech is converted into text.
3. The text is processed by the conversational AI.
4. An AI-generated response is produced.
5. The response can be converted back into speech.

This provides an interactive environment for practicing:

- Speaking
- Listening
- Conversational English
- Real-time communication

---

### 3. Slide Summarizer

The Slide Summarizer allows users to upload a `.pptx` presentation.

The system:

1. Accepts the PowerPoint file.
2. Extracts text and images from the slides.
3. Processes the extracted content.
4. Uses an AI model to generate content based on the slide.
5. Produces a presentation-style explanation for each slide.

This feature is useful for quickly understanding academic or business presentations.

---

### 4. Accounts and Progress

Each user has an account. Group discussions and voice chats are saved as text, so users can reread them or delete them one by one. The progress page shows practice sessions, days practised, the current streak and a notebook of every sentence the AI made sharper.

---

## System Modules

The project is organized around three major user-facing capabilities along with supporting application modules.

### Home Page Module

Provides the main interface and navigation to:

- Group Discussions
- One-on-One Conversations
- Slide Summarization

### User Module

Handles user interactions with the platform, including:

- Starting discussions
- Conversing with the AI
- Uploading presentations
- Accessing generated results
- Receiving a sharper version of their sentences in group discussions and voice chat

---

## Technology Stack

### Frontend

- HTML
- CSS
- JavaScript

### Backend

- Python
- Flask

### AI & Language Processing

- Google Generative AI
- Groq
- Deepgram SDK

### Presentation Processing

- `python-pptx`
- Pillow

### Other Technologies

- Flask-CORS
- REST-style API endpoints
- Session management
- File upload and processing

The project uses `python-pptx` for extracting information from PowerPoint files, Pillow for image processing, Google Generative AI for language generation, Groq for efficient AI processing, and Deepgram for speech processing.

---

## Architecture

The platform follows a web-based frontend/backend architecture.

```text
                         ┌──────────────────────┐
                         │        User          │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │    Web Interface     │
                         │   HTML/CSS/JS        │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │    Flask Backend     │
                         │       Python         │
                         └──────────┬───────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │                     │                     │
              ▼                     ▼                     ▼
      ┌───────────────┐     ┌───────────────┐     ┌───────────────┐
      │ Group         │     │ One-on-One    │     │ Slide         │
      │ Discussion    │     │ Conversation  │     │ Summarizer    │
      └───────┬───────┘     └───────┬───────┘     └───────┬───────┘
              │                     │                     │
              ▼                     ▼                     ▼
       Google GenAI /       Deepgram + AI          python-pptx
       Groq                  + Text-to-Speech       + Pillow
```

---

## How to run

```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # macOS/Linux: cp .env.example .env
python app.py
```

Add your own API keys to `.env`, then open http://127.0.0.1:5000 and create an account. Locally the app stores accounts in a small `practice.db` file.

## Deploying

`render.yaml` is included for Render. Set `GROQ_API_KEY`, `DEEPGRAM_API_KEY` and `GEMINI_API_KEY` as environment variables in Render, and set `DATABASE_URL` to a hosted Postgres database, because Render's free disk is erased on every restart. `APP_PASSWORD` is optional and puts a password in front of the whole site.