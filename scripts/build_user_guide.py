"""Generate documentation/JARVIS-User-Guide.pdf (requires reportlab)."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Preformatted, Spacer, Table, TableStyle, Image)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "documentation" / "JARVIS-User-Guide.pdf"
LOGO = ROOT / "resources" / "icons" / "icon.png"

CYAN = colors.HexColor("#00B8CC")
BLUE = colors.HexColor("#0077FF")
NAVY = colors.HexColor("#030B16")
PANEL = colors.HexColor("#EAF6FA")
TEXT = colors.HexColor("#13212E")
MUTED = colors.HexColor("#4A6275")
AMBER = colors.HexColor("#B36B00")

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=NAVY, spaceBefore=6, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("Body", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.6, leading=13.6, textColor=TEXT, spaceAfter=5)
BULLET = ParagraphStyle("Bullet", parent=BODY, leftIndent=12, bulletIndent=2, spaceAfter=2.5, bulletFontName="Helvetica")
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8.2, leading=11, textColor=MUTED)
TIP = ParagraphStyle("Tip", parent=BODY, fontSize=9.2, leading=13, textColor=colors.HexColor("#0A3D4A"), backColor=PANEL, borderPadding=6, spaceBefore=4, spaceAfter=8)
WARN = ParagraphStyle("Warn", parent=BODY, fontSize=9.2, leading=13, textColor=colors.HexColor("#5A3600"), backColor=colors.HexColor("#FFF4DF"), borderPadding=6, spaceBefore=4, spaceAfter=8)
CODE = ParagraphStyle("Code", parent=BODY, fontName="Courier", fontSize=8.8, leading=12, backColor=colors.HexColor("#F1F5F8"), borderPadding=5, textColor=NAVY, spaceBefore=2, spaceAfter=8)
TITLE = ParagraphStyle("Title", parent=H1, fontSize=30, leading=36, alignment=TA_CENTER, textColor=CYAN, spaceAfter=4)
SUB = ParagraphStyle("Sub", parent=BODY, fontSize=12, leading=16, alignment=TA_CENTER, textColor=MUTED)


def bullets(items):
    return [Paragraph(t, BULLET, bulletText="•") for t in items]


def table(rows, widths):
    header = [Paragraph(f"<b>{c}</b>", ParagraphStyle("th", parent=BODY, textColor=colors.white, fontSize=8.8, leading=11.5)) for c in rows[0]]
    data = [header]
    for r in rows[1:]:
        data.append([Paragraph(str(c), ParagraphStyle("td", parent=BODY, fontSize=8.6, leading=11.5, spaceAfter=0)) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F8FB")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C7DCE6")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def on_page(canvas, doc):
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(CYAN)
    canvas.rect(0, h - 17.2 * mm, w, 1.2 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 9.5)
    canvas.drawString(18 * mm, h - 10.5 * mm, "J.A.R.V.I.S.  AI DESKTOP ASSISTANT")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#9FDDE6"))
    canvas.drawRightString(w - 18 * mm, h - 10.5 * mm, "ClickLytics  ·  User Guide  ·  Version 2.0.0")
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(18 * mm, 10 * mm, "JARVIS AI Desktop Assistant — User Guide")
    canvas.drawRightString(w - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(colors.HexColor("#C7DCE6"))
    canvas.setLineWidth(0.4)
    canvas.line(18 * mm, 13.5 * mm, w - 18 * mm, 13.5 * mm)
    canvas.restoreState()


def story():
    s = []
    # Cover
    s.append(Spacer(1, 18 * mm))
    if LOGO.exists():
        s.append(Image(str(LOGO), width=38 * mm, height=38 * mm))
        s.append(Spacer(1, 6 * mm))
    s.append(Paragraph("J.A.R.V.I.S.", TITLE))
    s.append(Paragraph("Just A Rather Very Intelligent System", SUB))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph("AI Desktop Assistant — User Guide", SUB))
    s.append(Paragraph("Version 2.0.0  ·  Windows 10 and Windows 11 (64-bit)  ·  ClickLytics", SUB))
    s.append(Spacer(1, 10 * mm))
    s.append(Paragraph(
        "JARVIS is a private, local AI assistant that lives on your desktop. It shows live system information, "
        "a rotating 3D holographic Earth, the weather, your reminders and notes. It can talk with you, listen for "
        "the wake word \"Jarvis\", respond with a calm British male voice, follow your hand gestures through your "
        "webcam, open applications and control your media — all on your own computer.", BODY))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph("This guide is for everyone. You do not need programming knowledge.", TIP))
    s.append(Spacer(1, 8 * mm))
    s.append(table([
        ["Guide section", "What you will find"],
        ["1. System requirements", "What your computer needs."],
        ["2. Install JARVIS", "How to run JARVIS-Setup.exe and what to expect."],
        ["3. First-run setup", "The 6-step wizard that prepares JARVIS for your PC."],
        ["4. The dashboard", "What each panel shows and what each button does."],
        ["5. Talk to JARVIS", "Text commands, voice, wake word and push-to-talk."],
        ["6. Hand gestures", "Control the Earth, panels, voice and media with your hands."],
        ["7. Command Center", "Applications, quick commands, media and system actions."],
        ["8. Memory, notes and reminders", "Teach JARVIS who you are and what you need to remember."],
        ["9. Settings", "Change AI, voice, camera, look and privacy options."],
        ["10. Weather", "Choose your city and units."],
        ["11. Diagnostics and repair", "Fix common problems from inside the app."],
        ["12. Troubleshooting", "Quick answers for typical questions."],
        ["13. Uninstall and your data", "How to remove JARVIS and delete personal data."],
    ], [62 * mm, 112 * mm]))
    s.append(PageBreak())

    s.append(Paragraph("1. System requirements", H1))
    s.append(table([
        ["Item", "Minimum", "Recommended"],
        ["Operating system", "Windows 10 (64-bit), version 1909 or newer", "Windows 11 (64-bit), latest updates"],
        ["Processor", "4-core x64 CPU", "6-core or better"],
        ["Memory", "8 GB RAM (use qwen3.5:4b and Whisper \"base\")", "16 GB RAM or more"],
        ["Disk space", "About 2 GB free for the app", "About 10 GB free for AI models and voices"],
        ["Display", "1366 × 768", "1920 × 1080 or higher"],
        ["Webcam", "Optional (for hand gestures)", "Any 720p USB or built-in webcam"],
        ["Microphone and speakers", "Needed for voice features", "Headset or echo-cancelling microphone"],
        ["Internet", "Needed for installation, model downloads and weather", "Not needed for daily local use once models are installed"],
    ], [34 * mm, 68 * mm, 72 * mm]))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        "JARVIS runs artificial intelligence on your own computer through a free local engine called Ollama. "
        "You do not need a powerful graphics card, but a computer with more memory and a dedicated NVIDIA "
        "graphics card gives faster replies.", BODY))

    s.append(Paragraph("2. Install JARVIS", H1))
    s.append(Paragraph("Step 1 — Download the installer", H2))
    s.append(Paragraph("Download <b>JARVIS-Setup.exe</b> from the ClickLytics release link. The file is a single "
                       "Windows installer. You do not need Python, Node.js, Git or any other tool.", BODY))
    s.append(Paragraph("Step 2 — Run the installer", H2))
    s.append(Paragraph("Double-click <b>JARVIS-Setup.exe</b>. If Windows asks for permission, choose <b>Yes</b> "
                       "for the installer itself. JARVIS then installs into your own user folder "
                       "(<i>%LOCALAPPDATA%\\Programs\\JARVIS</i>), so it does not need administrator rights and "
                       "does not change system-wide settings.", BODY))
    s.append(Paragraph("Step 3 — Follow the installer screens", H2))
    for b in bullets([
        "<b>Welcome:</b> review the license and click <b>Next</b>.",
        "<b>Choose folder:</b> keep the default (recommended) or pick another folder. Paths with spaces or Unicode characters are supported.",
        "<b>Shortcuts:</b> desktop and Start Menu shortcuts are created automatically.",
        "<b>Install:</b> click <b>Install</b> and wait for the progress bar to finish.",
        "<b>Finish:</b> leave <b>Run JARVIS</b> checked and click <b>Finish</b>.",
    ]):
        s.append(b)
    s.append(Spacer(1, 1 * mm))
    s.append(Paragraph(
        "<b>Unsigned software notice.</b> This release is not signed with a commercial code-signing certificate. "
        "Windows SmartScreen may show the blue message \"Windows protected your PC\". Click <b>More info</b>, "
        "check that the file came from the ClickLytics release, then click <b>Run anyway</b>. Do not disable "
        "antivirus or SmartScreen on your computer.", WARN))
    s.append(Paragraph("What gets installed", H2))
    for b in bullets([
        "The JARVIS application window (Electron) with the futuristic dashboard.",
        "A private AI backend engine with Python and all libraries, so nothing else must be installed.",
        "Icons, fonts, the uninstaller and shortcuts.",
        "Your personal data folder is created separately at <i>%LOCALAPPDATA%\\JARVIS</i> on first launch.",
    ]):
        s.append(b)
    s.append(PageBreak())

    s.append(Paragraph("3. First-run setup", H1))
    s.append(Paragraph("The first time you open JARVIS, a friendly setup wizard opens. It checks your computer and "
                       "helps you download only what your computer needs. You can close the wizard with "
                       "<b>Skip for now</b> and complete it later from Settings.", BODY))
    s.append(table([
        ["Step", "What happens", "What you do"],
        ["1. Welcome", "JARVIS introduces itself and explains local AI.", "Click <b>Begin setup</b>."],
        ["2. Hardware check", "JARVIS reads your RAM, CPU, free disk space and detects whether Ollama and a Qwen model already exist.", "Wait a moment. Review the summary."],
        ["3. Local AI", "If Ollama is missing, JARVIS offers to open the official Ollama download page and guides you. You can also enter your Ollama address. When Ollama is ready, pick a Qwen model and click Download if it is not installed yet.", "Install Ollama if asked, then download the model. Progress, size and speed are shown."],
        ["4. Voice", "Shows detected microphones and speakers, and offers the speech recognition model and British voice download.", "Select your devices and download the voice if offered."],
        ["5. Permissions", "Asks your consent for microphone, camera and desktop automation.", "Turn on only what you want. You can change this any time."],
        ["6. Finish", "Initialises the database and tests the backend.", "Click <b>Finish &amp; open JARVIS</b>."],
    ], [27 * mm, 82 * mm, 65 * mm]))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph(
        "Downloads never repeat when a valid model or voice already exists. If a download is interrupted, "
        "start it again; JARVIS verifies the files and continues. The wizard closes automatically on later "
        "launches — JARVIS opens straight to the dashboard.", TIP))

    s.append(Paragraph("4. The dashboard", H1))
    s.append(Paragraph("JARVIS opens as a frameless window with three columns, a top bar and a bottom control bar.", BODY))
    s.append(table([
        ["Area", "What it shows", "Controls"],
        ["Top bar", "Animated JARVIS logo, Overview / Memory / Activity tabs, AI connection status, backend status light.", "Settings gear, compact mode, fullscreen, minimize, maximize, close."],
        ["Left column — System Vitals", "Real CPU, RAM, battery and charging state, disk usage and (where supported) GPU and temperature, refreshed every second.", "Nothing to press — data is live."],
        ["Left column — Hand Tracking", "Camera status, live preview, holographic hand skeleton, detected gesture and the gesture guide.", "Enable/disable camera, choose camera, show/hide preview, test camera."],
        ["Centre — 3D Earth", "A real-time Three.js Earth with glowing continent point clouds, atmosphere, connection arcs, technical rings and orbiting particles. It reacts to JARVIS: slow rotation when idle, rings while listening, fast scanning while thinking, waveforms while speaking, amber tones on error.", "Drag to rotate, scroll to zoom, use <b>Reset</b> to restore the view; supports webcam gestures."],
        ["Centre — Assistant", "JARVIS state indicator, live conversation, typed commands and spoken replies.", "Text box and Send, microphone (push-to-talk), Stop generation."],
        ["Right column — Local Time", "Digital clock with seconds, date, weekday and timezone.", "—"],
        ["Right column — Weather", "Temperature, condition, feels-like, humidity, wind, location, today's hourly and 7-day forecast.", "Search and select a city, switch °C / °F."],
        ["Right column — System Log", "Timestamped events that really happened: engine started, Ollama connected, voice ready, camera on, gesture detected, app launched, memory saved, weather updated, errors and recovery.", "—"],
        ["Bottom bar", "Command Center button, text input, quick microphone, previous / play-pause / next track, volume down / up, mute, audio output status.", "Every button performs a real action."],
    ], [30 * mm, 88 * mm, 56 * mm]))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph("Window controls: the top-right buttons minimise, maximise and close JARVIS. By default, closing "
                       "hides JARVIS to the system tray so it keeps listening for the wake word; use the tray icon "
                       "menu and choose <b>Quit JARVIS</b> to exit fully. You can change this in Settings.", BODY))
    s.append(PageBreak())

    s.append(Paragraph("5. Talk to JARVIS", H1))
    s.append(Paragraph("Type a command", H2))
    s.append(Paragraph("Click the text box at the bottom of the centre panel (or in the bottom bar), type your "
                       "request and press <b>Enter</b>. Simple questions such as \"what time is it\", \"open Chrome\" "
                       "or \"increase volume\" are answered immediately by a fast built-in command router. Other "
                       "questions go to the local AI model and stream into the conversation.", BODY))
    s.append(Paragraph("Things you can say or type", H2))
    for b in bullets([
        "<i>Jarvis, are you there?</i> — JARVIS answers in character.",
        "<i>Open Visual Studio Code.</i> — launches the application.",
        "<i>How is my system performing?</i> — reads real CPU and memory values.",
        "<i>Remember that my name is Asim.</i> — saves a memory that survives restarts.",
        "<i>Remind me tomorrow at 5 PM to study cybersecurity.</i> — creates a reminder with a Windows notification.",
        "<i>What's the weather in London?</i> — fetches live weather.",
        "<i>Set a timer for 10 minutes.</i> — starts a countdown.",
        "<i>What is 18% of 250?</i> — calculates instantly.",
        "<i>Take a screenshot.</i> — asks for confirmation first, then captures the screen.",
    ]):
        s.append(b)
    s.append(Paragraph("Voice — wake word", H2))
    s.append(Paragraph("When voice is enabled in Settings, JARVIS listens quietly for the wake word <b>\"Jarvis\"</b>. "
                       "Say \"Jarvis\" and then your request: \"Jarvis, what is the weather today?\". A chime and a "
                       "cyan listening indicator show that JARVIS heard you. JARVIS stops listening while it speaks "
                       "so it does not answer itself. Turn voice on or off from the bottom bar microphone button or "
                       "Settings → Voice.", BODY))
    s.append(Paragraph("Push-to-talk", H2))
    s.append(Paragraph("Click and hold the microphone button next to the text box, speak, then release. Or press "
                       "<b>Ctrl + Shift + Space</b> from anywhere in Windows to bring JARVIS forward and start "
                       "listening.", BODY))
    s.append(Paragraph("Spoken replies", H2))
    s.append(Paragraph("JARVIS speaks through your selected speaker with a calm British male voice (Piper, "
                       "\"Alan\"). The circular visualizer around the Earth reacts to the real audio. Use the "
                       "<b>Stop generation</b> button to cancel a long reply. Change voice, speed and volume in "
                       "Settings → Voice.", BODY))

    s.append(Paragraph("6. Hand gestures (webcam)", H1))
    s.append(Paragraph("Turn on the camera in the Hand Tracking panel or with the command <i>/camera</i>. The camera "
                       "only runs while enabled, shows a status light when active and is released immediately when "
                       "you switch it off or close JARVIS. Hold your hand about 40–80 cm from the webcam in good light.", BODY))
    s.append(table([
        ["Gesture", "What it does"],
        ["Open palm", "Activates gesture interaction (wakes the gesture engine)."],
        ["Pinch and drag", "Rotates the holographic Earth."],
        ["Two hands moving apart (expansion)", "Zooms the Earth in."],
        ["Two hands moving together (contraction)", "Zooms the Earth out."],
        ["Swipe left with one hand", "Previous panel / tab."],
        ["Swipe right with one hand", "Next panel / tab."],
        ["Thumbs up", "Starts voice listening (push-to-talk)."],
        ["Closed fist", "Puts JARVIS to sleep or mutes the assistant."],
        ["Victory sign (two fingers)", "Plays or pauses media."],
    ], [62 * mm, 112 * mm]))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph("Gestures have smoothing, debounce and cool-down so accidental movements do not trigger "
                       "actions. The gesture guide inside the Hand Tracking panel shows the same list any time.", TIP))
    s.append(PageBreak())

    s.append(Paragraph("7. Command Center", H1))
    s.append(Paragraph("Click <b>Command Center</b> in the bottom-left corner of the dashboard. It groups every "
                       "automation feature in one place. If a feature is not available on your computer, JARVIS "
                       "shows the actual reason and a recovery step instead of failing silently.", BODY))
    s.append(table([
        ["Category", "What you can do"],
        ["Applications", "Open Chrome, Edge, Firefox, VS Code, Windows Terminal, Command Prompt, PowerShell, Spotify, Calculator, Notepad, File Explorer, Word, Excel, Discord, Steam and any custom app you add with its path. List installed applications. Close an app — JARVIS always asks for confirmation."],
        ["Quick commands", "<b>/note</b> create a note · <b>/weather</b> show or change weather · <b>/camera</b> toggle camera · <b>/listen</b> toggle voice listening · <b>/vitals</b> system status · <b>/memory</b> open memories · <b>/reminder</b> create a reminder · <b>/timer</b> start a timer · <b>/settings</b> open Settings · <b>/help</b> list commands."],
        ["Media", "Previous track, Play / Pause, Next track, Volume down, Volume up, Mute."],
        ["System", "Take a screenshot (with confirmation), open Documents or Downloads, open a website, search the web, lock, sleep, restart or shut down the computer (each power action needs confirmation)."],
    ], [30 * mm, 144 * mm]))

    s.append(Paragraph("8. Memory, notes, reminders and timers", H1))
    s.append(Paragraph("JARVIS keeps your information in a local SQLite database, so it remembers you after "
                       "restarts and computer reboots. Open the <b>Memory</b> tab in the top bar to see, search, "
                       "edit, pin, delete, export or import memories. Memories can hold preferences, personal "
                       "facts, names, projects, goals, important dates and custom instructions.", BODY))
    for b in bullets([
        "<b>Teach:</b> \"Jarvis, remember that my name is Asim.\" or \"Jarvis, remember that I am studying computer science.\"",
        "<b>Ask:</b> \"Jarvis, what do you remember about my current project?\"",
        "<b>Pin:</b> pinned memories are always used as context in conversations.",
        "<b>Delete:</b> ask JARVIS to forget something, or delete it in the Memory tab. Clearing all memories asks for confirmation.",
        "<b>Notes:</b> create and edit quick notes from the Memory tab or with <i>/note</i>.",
        "<b>Reminders:</b> \"Jarvis, remind me tomorrow at 5 PM to study cybersecurity.\" JARVIS sends a Windows notification and a dashboard alert at the right time. Reminders are stored, so they survive restarts.",
        "<b>Timers:</b> \"Jarvis, set a timer for 10 minutes.\" A chime and notification sound when time is up.",
    ]):
        s.append(b)
    s.append(Paragraph("Passwords and other secrets are never stored in plain text. JARVIS uses encrypted storage "
                       "for credentials on Windows and never writes private memory content into diagnostic logs.", BODY))

    s.append(Paragraph("9. Settings", H1))
    s.append(Paragraph("Click the gear icon in the top bar. Every change saves automatically — no configuration "
                       "files or environment variables to edit. The tabs are:", BODY))
    s.append(table([
        ["Tab", "Options"],
        ["General", "Your name, preferred form of address (default \"Sir\"), language, start with Windows, minimise to tray, startup greeting, always-on-top."],
        ["Artificial Intelligence", "Ollama address (default http://127.0.0.1:11434), installed models, download a model with live progress, select model (default qwen3.5:4b), context size, temperature, response length, fast mode, reasoning mode, preload model."],
        ["Voice", "Enable voice assistant, microphone and speaker selection, wake phrase (default \"Jarvis\"), wake-word sensitivity, Piper voice, speech speed, recognition quality, download voice / speech model, test microphone (live meter) and test speaker."],
        ["Camera", "Camera selection, enable hand tracking, tracking quality (FPS and resolution), gesture on/off list, preview visibility, test camera &amp; MediaPipe status."],
        ["Appearance", "Window transparency, animation intensity, globe quality, accent colour, font size, fullscreen, reduced motion, performance mode."],
        ["Privacy &amp; Security", "Consent switches for microphone, camera and desktop automation, local memory controls, export, delete all personal data (with confirmation), diagnostic log settings."],
        ["Diagnostics &amp; Advanced", "Run diagnostics, repair installation, restart backend, restart AI engine, verify AI model, restore default settings, open logs, export diagnostic report, check for updates, about."],
    ], [38 * mm, 136 * mm]))

    s.append(Paragraph("10. Weather", H1))
    s.append(Paragraph("The weather card on the right shows live data from Open-Meteo. Click the location or the "
                       "search field, type a city name and choose the correct result. Use the °C / °F button to "
                       "switch units. JARVIS caches the last weather so it still shows something useful when the "
                       "internet is offline. You can also ask: \"Jarvis, what's the weather in Tokyo?\"", BODY))

    s.append(PageBreak())
    s.append(Paragraph("11. Diagnostics and repair", H1))
    s.append(Paragraph("Open <b>Settings → Diagnostics</b> when something does not work. JARVIS performs real "
                       "checks of the backend service, Python runtime, required libraries, cryptography, native "
                       "DLLs, Ollama, the AI model, microphone, speakers, speech recognition, voice synthesis, "
                       "camera, MediaPipe, desktop automation, database, configuration, storage and hardware.", BODY))
    for b in bullets([
        "<b>Run Diagnostics</b> — shows PASS, FAIL or NOT TESTED for each check with a readable reason.",
        "<b>Repair Installation</b> — re-checks and restores missing configuration or download links without touching your memories.",
        "<b>Restart Backend</b> — stops and restarts the local engine if the connection was lost.",
        "<b>Restart AI Engine</b> — asks Ollama to reload the selected model.",
        "<b>Test Microphone / Test Speakers / Test Camera / Verify AI Model</b> — quick individual checks.",
        "<b>Open Logs</b> — opens the folder with log files.",
        "<b>Export Diagnostic Report</b> — saves a text report (without private memory content) that you can share for support.",
        "<b>Restore Default Settings</b> — resets settings only; memories and notes stay.",
    ]):
        s.append(b)

    s.append(Paragraph("12. Troubleshooting", H1))
    s.append(table([
        ["Problem", "What to do"],
        ["\"AI engine offline\" or AI replies say Ollama is not reachable", "Ollama must be running. Open Start menu, start Ollama (or open Settings → AI and click retry/start). Check the address is http://127.0.0.1:11434. If the model is missing, click Download next to qwen3.5:4b."],
        ["No voice or JARVIS does not hear me", "Check Windows Settings → Privacy & security → Microphone and allow desktop apps. In Settings → Voice select the correct microphone, raise sensitivity slightly and click Test microphone. Make sure voice is enabled."],
        ["Wake word does not work", "Wake-word detection needs the OpenWakeWord files and an English wake phrase \"Jarvis\" (custom phrases require a matching model). Increase sensitivity, reduce background noise, or hold the microphone button / press Ctrl+Shift+Space."],
        ["JARVIS does not speak", "Check Windows volume and output device in Settings → Voice, click Test speaker, and make sure the voice \"Alan\" is downloaded."],
        ["Camera shows nothing", "Close other apps using the camera (Teams, Zoom, Camera). Allow camera access in Windows Settings → Privacy → Camera. In Settings → Camera choose another camera and click Test camera."],
        ["Hand gestures feel slow or trigger too often", "Use a well-lit room, keep one hand in view, increase distance slightly. Lower tracking quality in Settings → Camera to raise speed, and adjust gesture switches."],
        ["\"Open VS Code\" cannot find the app", "The app must be installed normally with a Start Menu shortcut. Add custom applications in Command Center → Applications → Add custom app with the path to the .exe."],
        ["Installer shows \"Windows protected your PC\"", "The build is unsigned. Click More info → Run anyway if you trust the source, or use a signed release."],
        ["Backend unavailable / window opens empty", "Wait a few seconds; JARVIS restarts a stopped backend automatically up to 3 times. Then use Settings → Diagnostics → Restart Backend or Repair Installation. Reinstall over the old version if needed; your data is kept."],
        ["JARVIS opens but closes immediately", "Another instance may be running in the system tray — click the tray icon. Check Task Manager for JARVIS.exe and end old tasks, then start again."],
        ["Weather is wrong or missing", "Select your city again in the weather card. Offline, JARVIS shows cached data."],
        ["Antivirus warns about the installer", "Unsigned installers can trigger heuristic warnings. Only download from the official ClickLytics release link, verify the SHA-256 checksum, and never disable antivirus protection."],
    ], [52 * mm, 122 * mm]))

    s.append(Paragraph("13. Uninstall and your data", H1))
    s.append(Paragraph("Open <b>Settings → Apps → Installed apps</b> in Windows, find <b>JARVIS AI Desktop Assistant</b> "
                       "and choose <b>Uninstall</b>. A repair install can be done by running JARVIS-Setup.exe again; "
                       "your memories, notes, reminders, settings and downloaded models stay in place.", BODY))
    s.append(Paragraph("Your data folder is <b>%LOCALAPPDATA%\\JARVIS</b>. The uninstaller keeps it so you do not "
                       "lose your memories if you reinstall. To remove everything: uninstall JARVIS, then delete "
                       "that folder. You can also delete personal data inside the app from Settings → Privacy &amp; "
                       "Security before uninstalling. The separate Ollama program and its AI models are not removed "
                       "by the JARVIS uninstaller; uninstall Ollama separately if you no longer want it.", BODY))

    s.append(Paragraph("Quick reference", H1))
    s.append(table([
        ["Item", "Value"],
        ["Global push-to-talk", "Ctrl + Shift + Space"],
        ["Default wake word", "Jarvis"],
        ["Default AI model", "qwen3.5:4b (Ollama at http://127.0.0.1:11434)"],
        ["Default voice", "Alan — calm British male (Piper, en_GB-alan-medium)"],
        ["Quick commands", "/note  /weather  /camera  /listen  /vitals  /memory  /reminder  /timer  /settings  /help"],
        ["Install folder", "%LOCALAPPDATA%\\Programs\\JARVIS"],
        ["Data folder", "%LOCALAPPDATA%\\JARVIS"],
        ["Backend network address", "127.0.0.1 only (never exposed to the network)"],
    ], [48 * mm, 126 * mm]))
    s.append(Spacer(1, 4 * mm))
    s.append(Paragraph(
        "JARVIS is a local assistant. AI answers can be wrong or incomplete — check important information. "
        "The application does not replace professional advice or system security tools. "
        "© 2026 ClickLytics. JARVIS AI Desktop Assistant 2.0.0. Third-party notices are in THIRD-PARTY-NOTICES.txt.", SMALL))
    return s


def main():
    doc = BaseDocTemplate(str(OUT), pagesize=A4,
                          leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm, bottomMargin=18 * mm,
                          title="JARVIS AI Desktop Assistant — User Guide", author="ClickLytics",
                          subject="Installation and usage guide for J.A.R.V.I.S. 2.0.0")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=on_page)])
    doc.build(story())
    print("Wrote", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
