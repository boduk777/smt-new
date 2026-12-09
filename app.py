import os
import shutil
import random
import streamlit as st
import chess
import chess.svg
import chess.engine
import base64

# ---------------------------------------------------------
# PAGE CONFIG & STYLING
# ---------------------------------------------------------
st.set_page_config(
    page_title="Anime Chess vs. Stockfish 3400",
    page_icon="⚔️",
    layout="wide",
)

st.markdown("""
<style>
    .stApp {
        background-color: #0e1117;
        color: #fafafa;
    }
    .ult-card {
        background: linear-gradient(135deg, #1e1b4b 0%, #311042 100%);
        border: 1px solid #8b5cf6;
        border-radius: 10px;
        padding: 15px;
        margin-bottom: 10px;
    }
    .boss-card {
        background: linear-gradient(135deg, #2a0808 0%, #1a1a1a 100%);
        border: 1px solid #ef4444;
        border-radius: 10px;
        padding: 15px;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# ANIME ROSTER DEFINITIONS
# ---------------------------------------------------------
ANIME_CHARACTERS = {
    "Satoru Gojo (JJK)": {
        "piece_type": chess.QUEEN,
        "piece_name": "Queen",
        "ability_name": "🟣 Hollow Purple (虚式「茈」)",
        "description": "Fires an imaginary mass beam straight up Gojo's current file (column), obliterating ALL Black pieces (except the King) in that file!",
        "cooldown": 4,
        "color": "#a855f7",
    },
    "Naruto Uzumaki": {
        "piece_type": chess.KNIGHT,
        "piece_name": "Knight",
        "ability_name": "🍥 Shadow Clone Jutsu (影分身の術)",
        "description": "Summons up to 2 loyal White Pawns on empty squares adjacent to Naruto.",
        "cooldown": 3,
        "color": "#f97316",
    },
    "Levi Ackerman (AoT)": {
        "piece_type": chess.ROOK,
        "piece_name": "Rook",
        "ability_name": "⚔️ Beyblade Spin Slash",
        "description": "Slashes all 8 squares immediately surrounding Levi, destroying every enemy piece adjacent to him (except the King).",
        "cooldown": 4,
        "color": "#10b981",
    },
    "Goku (Ultra Instinct)": {
        "piece_type": chess.BISHOP,
        "piece_name": "Bishop",
        "ability_name": "⚡ Instant Transmission",
        "description": "Teleports Goku to ANY empty square on the entire board without using your normal turn.",
        "cooldown": 3,
        "color": "#38bdf8",
    },
    "Sung Jin-Woo (Solo Leveling)": {
        "piece_type": chess.KING,
        "piece_name": "King",
        "ability_name": "🌑 Arise (Shadow Extraction)",
        "description": "Resurrects the strongest Black piece you have captured so far as a loyal White piece on an empty square near your King!",
        "cooldown": 5,
        "color": "#6366f1",
    },
    "Megumin (KonoSuba)": {
        "piece_type": chess.PAWN,
        "piece_name": "Pawn",
        "ability_name": "💥 EXPLOSION!!",
        "description": "Detonates a 3x3 blast on the enemy's side of the board (ranks 5-8), destroying all Black pieces in the radius (except King). Megumin falls asleep (stunned for 1 turn).",
        "cooldown": 5,
        "color": "#ef4444",
    }
}

# ---------------------------------------------------------
# ENGINE DISCOVERY
# ---------------------------------------------------------
def find_stockfish_path():
    # Common Linux/Streamlit Cloud paths + local fallbacks
    possible_paths = [
        shutil.which("stockfish"),
        "/usr/games/stockfish",
        "/usr/bin/stockfish",
        "/usr/local/bin/stockfish",
        "stockfish.exe",
    ]
    for path in possible_paths:
        if path and os.path.exists(path):
            return path
    return None

# ---------------------------------------------------------
# INITIALIZE SESSION STATE
# ---------------------------------------------------------
if "board" not in st.session_state:
    st.session_state.board = chess.Board()
if "selected_chars" not in st.session_state:
    st.session_state.selected_chars = ["Satoru Gojo (JJK)", "Levi Ackerman (AoT)", "Naruto Uzumaki"]
if "cooldowns" not in st.session_state:
    st.session_state.cooldowns = {char: 0 for char in ANIME_CHARACTERS}
if "captured_by_white" not in st.session_state:
    st.session_state.captured_by_white = []
if "battle_log" not in st.session_state:
    st.session_state.battle_log = ["⚔️ Match initialized! Stockfish 3400 awaits."]
if "last_move" not in st.session_state:
    st.session_state.last_move = None
if "custom_sf_path" not in st.session_state:
    st.session_state.custom_sf_path = find_stockfish_path() or ""

# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------
def log_event(msg):
    st.session_state.battle_log.insert(0, msg)

def build_custom_board(black_config):
    board = chess.Board()
    # Keep White standard
    # Rebuild Black's side based on user editor
    for sq in chess.SQUARES:
        if chess.square_rank(sq) in [6, 7]:
            board.remove_piece_at(sq)

    # Always keep Black King on e8 so Stockfish & game logic remain valid
    board.set_piece_at(chess.E8, chess.Piece(chess.KING, chess.BLACK))

    piece_placements = [
        ("Queen", chess.QUEEN, [chess.D8]),
        ("Rooks", chess.ROOK, [chess.A8, chess.H8]),
        ("Bishops", chess.BISHOP, [chess.C8, chess.F8]),
        ("Knights", chess.KNIGHT, [chess.B8, chess.G8]),
        ("Pawns", chess.PAWN, [chess.A7, chess.B7, chess.C7, chess.D7, chess.E7, chess.F7, chess.G7, chess.H7]),
    ]

    for label, p_type, squares in piece_placements:
        count = black_config[label]
        for sq in squares[:count]:
            board.set_piece_at(sq, chess.Piece(p_type, chess.BLACK))

    board.clear_stack()
    return board

def get_stockfish_move(board, skill_level, think_time):
    sf_path = st.session_state.custom_sf_path
    if not sf_path or not os.path.exists(sf_path):
        # Fallback if binary isn't found locally
        legal = list(board.legal_moves)
        return random.choice(legal) if legal else None

    try:
        with chess.engine.SimpleEngine.popen_uci(sf_path) as engine:
            engine.configure({"Skill Level": skill_level})
            # Because anime powers can create asymmetric boards, sanitize castling rights
            board.castling_rights = board.clean_castling_rights()
            result = engine.play(board, chess.engine.Limit(time=think_time))
            return result.move
    except Exception as e:
        log_event(f"⚠️ Stockfish adapted to anime distortion ({e}). Using tactical fallback.")
        legal = list(board.legal_moves)
        return random.choice(legal) if legal else None

def trigger_anime_ability(char_name, target_sq=None):
    board = st.session_state.board
    data = ANIME_CHARACTERS[char_name]
    p_type = data["piece_type"]

    # Find White's piece corresponding to this character
    my_squares = list(board.pieces(p_type, chess.WHITE))
    if not my_squares:
        st.warning(f"{char_name}'s piece ({data['piece_name']}) has already fallen!")
        return False

    origin_sq = my_squares[0]
    destroyed = 0

    if char_name == "Satoru Gojo (JJK)":
        file_idx = chess.square_file(origin_sq)
        for rank in range(8):
            sq = chess.square(file_idx, rank)
            piece = board.piece_at(sq)
            if piece and piece.color == chess.BLACK and piece.piece_type != chess.KING:
                st.session_state.captured_by_white.append(piece.piece_type)
                board.remove_piece_at(sq)
                destroyed += 1
        log_event(f"🟣 GOJO USED HOLLOW PURPLE on file {chess.FILE_NAMES[file_idx].upper()}! Obliterated {destroyed} enemy pieces!")

    elif char_name == "Naruto Uzumaki":
        file_idx = chess.square_file(origin_sq)
        rank_idx = chess.square_rank(origin_sq)
        spawned = 0
        for df in [-1, 0, 1]:
            for dr in [-1, 0, 1]:
                if spawned >= 2:
                    break
                nf, nr = file_idx + df, rank_idx + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    nsq = chess.square(nf, nr)
                    if board.piece_at(nsq) is None:
                        board.set_piece_at(nsq, chess.Piece(chess.PAWN, chess.WHITE))
                        spawned += 1
        log_event(f"🍥 NARUTO USED SHADOW CLONE JUTSU! Summoned {spawned} Shadow Clone Pawns!")

    elif char_name == "Levi Ackerman (AoT)":
        file_idx = chess.square_file(origin_sq)
        rank_idx = chess.square_rank(origin_sq)
        for df in [-1, 0, 1]:
            for dr in [-1, 0, 1]:
                if df == 0 and dr == 0:
                    continue
                nf, nr = file_idx + df, rank_idx + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    nsq = chess.square(nf, nr)
                    piece = board.piece_at(nsq)
                    if piece and piece.color == chess.BLACK and piece.piece_type != chess.KING:
                        st.session_state.captured_by_white.append(piece.piece_type)
                        board.remove_piece_at(nsq)
                        destroyed += 1
        log_event(f"⚔️ LEVI SPIN-SLASHED surrounding squares! Eliminated {destroyed} enemies!")

    elif char_name == "Goku (Ultra Instinct)":
        if target_sq is None or board.piece_at(target_sq) is not None:
            st.warning("Select an empty destination square for Instant Transmission!")
            return False
        board.remove_piece_at(origin_sq)
        board.set_piece_at(target_sq, chess.Piece(chess.BISHOP, chess.WHITE))
        log_event(f"⚡ GOKU used Instant Transmission to {chess.square_name(target_sq)}!")

    elif char_name == "Sung Jin-Woo (Solo Leveling)":
        if not st.session_state.captured_by_white:
            st.warning("No fallen enemies to extract yet! Capture a piece first.")
            return False
        strongest = max(st.session_state.captured_by_white)
        empty_sqs = [sq for sq in chess.SQUARES if board.piece_at(sq) is None and chess.square_rank(sq) <= 3]
        if not empty_sqs:
            st.warning("No empty squares on your half of the board!")
            return False
        spawn_sq = random.choice(empty_sqs)
        st.session_state.captured_by_white.remove(strongest)
        board.set_piece_at(spawn_sq, chess.Piece(strongest, chess.WHITE))
        p_symbol = chess.piece_name(strongest).capitalize()
        log_event(f"🌑 SUNG JIN-WOO COMMANDED 'ARISE'! Resurrected a Shadow {p_symbol} on {chess.square_name(spawn_sq)}!")

    elif char_name == "Megumin (KonoSuba)":
        if target_sq is None:
            st.warning("Select a target center square for Explosion!")
            return False
        tf, tr = chess.square_file(target_sq), chess.square_rank(target_sq)
        for df in [-1, 0, 1]:
            for dr in [-1, 0, 1]:
                nf, nr = tf + df, tr + dr
                if 0 <= nf < 8 and 0 <= nr < 8:
                    nsq = chess.square(nf, nr)
                    piece = board.piece_at(nsq)
                    if piece and piece.color == chess.BLACK and piece.piece_type != chess.KING:
                        st.session_state.captured_by_white.append(piece.piece_type)
                        board.remove_piece_at(nsq)
                        destroyed += 1
        log_event(f"💥 MEGUMIN CAST EXPLOSION on {chess.square_name(target_sq)}! Vaporized {destroyed} enemy pieces!")

    st.session_state.cooldowns[char_name] = data["cooldown"]
    return True

def render_board_svg(board):
    svg = chess.svg.board(
        board=board,
        lastmove=st.session_state.last_move,
        size=520,
        colors={
            "square light": "#e2e8f0",
            "square dark": "#475569",
            "margin": "#0f172a",
            "coord": "#94a3b8",
        }
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f'<img src="data:image/svg+xml;base64,{b64}" style="max-width:100%; border-radius:8px; border: 2px solid #334155;"/>'

# ---------------------------------------------------------
# SIDEBAR: BOSS & ANIME SQUAD CUSTOMIZER
# ---------------------------------------------------------
with st.sidebar:
    st.title("⚙️ Match Customizer")

    st.subheader("1. Select Your Anime Squad")
    selected = st.multiselect(
        "Choose up to 4 Anime Heroes:",
        options=list(ANIME_CHARACTERS.keys()),
        default=st.session_state.selected_chars,
        max_selections=4,
    )
    st.session_state.selected_chars = selected

    st.divider()
    st.subheader("2. Stockfish Boss Editor")
    boss_elo_label = st.select_slider(
        "Stockfish Power Level",
        options=["Level 5 (1500)", "Level 10 (2200)", "Level 15 (2800)", "Level 20 ANIME BOSS (3400+)"],
        value="Level 20 ANIME BOSS (3400+)"
    )
    skill_map = {
        "Level 5 (1500)": 5,
        "Level 10 (2200)": 10,
        "Level 15 (2800)": 15,
        "Level 20 ANIME BOSS (3400+)": 20,
    }
    sf_skill = skill_map[boss_elo_label]
    think_time = st.slider("Stockfish Think Time (sec)", 0.1, 2.0, 0.4, 0.1)

    st.markdown("**Edit Stockfish's Army:**")
    col_a, col_b = st.columns(2)
    with col_a:
        sf_queens = st.number_input("Black Queens", 0, 1, 1)
        sf_rooks = st.number_input("Black Rooks", 0, 2, 2)
        sf_bishops = st.number_input("Black Bishops", 0, 2, 2)
    with col_b:
        sf_knights = st.number_input("Black Knights", 0, 2, 2)
        sf_pawns = st.number_input("Black Pawns", 0, 8, 8)

    if st.button("🔥 Start / Reset Match with Settings", use_container_width=True, type="primary"):
        black_cfg = {
            "Queen": sf_queens,
            "Rooks": sf_rooks,
            "Bishops": sf_bishops,
            "Knights": sf_knights,
            "Pawns": sf_pawns,
        }
        st.session_state.board = build_custom_board(black_cfg)
        st.session_state.cooldowns = {char: 0 for char in ANIME_CHARACTERS}
        st.session_state.captured_by_white = []
        st.session_state.last_move = None
        st.session_state.battle_log = [f"🔥 New Battle started against {boss_elo_label}!"]
        st.rerun()

    with st.expander("🔧 Engine Status"):
        detected = find_stockfish_path()
        if detected:
            st.success(f"Stockfish detected: `{detected}`")
        else:
            st.warning("Stockfish binary not found automatically. Using built-in tactical fallback unless path is provided below.")
            st.session_state.custom_sf_path = st.text_input("Custom Stockfish Path", value=st.session_state.custom_sf_path)

# ---------------------------------------------------------
# MAIN ARENA LAYOUT
# ---------------------------------------------------------
st.title("⚔️ ANIME CHESS vs. STOCKFISH 20 (3400 ELO)")

board = st.session_state.board

# Check Game Over
if board.is_checkmate():
    winner = "YOU (ANIME SQUAD)" if board.turn == chess.BLACK else "STOCKFISH 3400"
    st.balloons()
    st.success(f"🏆 CHECKMATE! Winner: **{winner}**!")
elif board.is_stalemate() or board.is_insufficient_material():
    st.info("🤝 Draw! Neither side can force checkmate.")

col_board, col_powers = st.columns([1.15, 1])

# LEFT COLUMN: CHESSBOARD & MOVE EXECUTION
with col_board:
    st.markdown(render_board_svg(board), unsafe_allow_html=True)

    st.markdown("### 🎯 Make Your Move")
    if board.turn == chess.WHITE and not board.is_game_over():
        legal_moves = list(board.legal_moves)
        # Format moves nicely (e.g., "Qd1 -> h5 (Qh5)")
        move_options = {f"{board.san(m)}  ({chess.square_name(m.from_square)} → {chess.square_name(m.to_square)})": m for m in legal_moves}

        m_col1, m_col2 = st.columns([3, 1])
        with m_col1:
            chosen_label = st.selectbox("Choose Legal Move:", options=list(move_options.keys()), label_visibility="collapsed")
        with m_col2:
            play_clicked = st.button("Play Move", use_container_width=True, type="primary")

        if play_clicked and chosen_label:
            move = move_options[chosen_label]
            if board.is_capture(move):
                cap_piece = board.piece_at(move.to_square)
                if cap_piece:
                    st.session_state.captured_by_white.append(cap_piece.piece_type)

            board.push(move)
            st.session_state.last_move = move
            log_event(f"⬜ You played **{chosen_label.split()[0]}**")

            # Tick down cooldowns
            for c in st.session_state.cooldowns:
                if st.session_state.cooldowns[c] > 0:
                    st.session_state.cooldowns[c] -= 1

            # Stockfish responds immediately if game isn't over
            if not board.is_game_over():
                with st.spinner("Stockfish 3400 is calculating..."):
                    sf_move = get_stockfish_move(board, sf_skill, think_time)
                    if sf_move:
                        sf_san = board.san(sf_move)
                        board.push(sf_move)
                        st.session_state.last_move = sf_move
                        log_event(f"⬛ Stockfish 3400 played **{sf_san}**")
            st.rerun()

# RIGHT COLUMN: ANIME ULTIMATE ABILITIES & BATTLE LOG
with col_powers:
    st.markdown("### ⚡ Anime Ultimate Abilities")
    if not st.session_state.selected_chars:
        st.info("Select Anime Characters in the left sidebar to unlock their powers!")

    for char in st.session_state.selected_chars:
        info = ANIME_CHARACTERS[char]
        cd = st.session_state.cooldowns[char]
        has_piece = len(board.pieces(info["piece_type"], chess.WHITE)) > 0

        st.markdown(f"""
        <div class="ult-card" style="border-color: {info['color']};">
            <strong>{char}</strong> — <em>Bound to your {info['piece_name']}</em><br/>
            <span style="color:{info['color']}; font-weight:bold;">{info['ability_name']}</span><br/>
            <small>{info['description']}</small>
        </div>
        """, unsafe_allow_html=True)

        target_sq = None
        if char in ["Goku (Ultra Instinct)", "Megumin (KonoSuba)"]:
            sq_name = st.selectbox(
                f"Target Square for {char.split()[0]}:",
                options=chess.SQUARE_NAMES,
                index=36,
                key=f"target_{char}"
            )
            target_sq = chess.parse_square(sq_name)

        btn_label = (
            f"💀 {info['piece_name']} Defeated" if not has_piece
            else f"⏳ Cooldown: {cd} turns" if cd > 0
            else f"🔥 ACTIVATE {info['ability_name'].split('(')[0].strip()}"
        )

        if st.button(btn_label, key=f"btn_{char}", disabled=(not has_piece or cd > 0 or board.is_game_over()), use_container_width=True):
            if trigger_anime_ability(char, target_sq):
                st.rerun()

    st.divider()
    st.markdown("### 📜 Battle Log")
    for entry in st.session_state.battle_log[:8]:
        st.markdown(f"- {entry}")
