CRICKET TOURNAMENT ARENA V5 - FRESH PROJECT

This is a fresh V5 foundation. It does not reuse the old V4.1 source.

Included in this first build:
- Telegram bot startup and SQLite persistence
- /newgame with one-active-match-per-group protection
- Host claim button (first click becomes host)
- SOLO / 1v1 / TEAM mode selection
- Team A / Team B player registration by reply or Telegram ID
- Host-only player removal
- Team roster display and match setup
- Toss: even/odd and dice
- Match start and basic live scorecard
- DM scoring flow foundation for selected striker and bowler
- Host-only match pause/resume/end confirmation
- Creator-only 4-digit end-game code setup
- Basic match state persistence

Important:
This is Phase 1 foundation, not yet the complete 51-feature V5 engine.
Advanced rules such as all timeout penalties, reminders, over rotation,
wickets/new-batter workflow, no-ball combinations, animations, complete
scorecards, tournament tables, player career statistics, awards and custom
scoreboard posters are planned for the next implementation phases.

ANDROID SETUP (Termux or another Python environment):
1. Create a Telegram bot with @BotFather and copy its token.
2. Rename .env.example to .env and fill BOT_TOKEN and CREATOR_ID.
3. Install Python 3.11+.
4. Run: pip install -r requirements.txt
5. Set environment variables from .env using your hosting dashboard,
   or export them in Termux.
6. Run: python main.py

Do not share your bot token with anyone.
For free hosting, uptime and persistent storage depend on the provider.
Use persistent storage for the SQLite database; ephemeral disks can lose data.
