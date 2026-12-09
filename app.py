"""
⚔️ Anime Chess vs Stockfish
You play with anime characters that have special powers.
Stockfish plays with normal pieces. Piece counts for both sides are editable.
Deploy on Streamlit Community Cloud (see README.md).
"""
import os
import random
import shutil
from dataclasses import dataclass
from typing import Callable, Optional

import chess
import chess.engine
import streamlit as st

st.set_page_config(page_title="Anime Chess vs Stockfish", page_icon="♟️", layout="centered")

OPP_NAME = "Stockfish 20 Anime (3400)"
PIECE_TYPES = [chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
PT_NAME = {chess.KING: "King", chess.QUEEN: "Queen", chess.ROOK: "Rook",
           chess.BISHOP: "Bishop", chess.KNIGHT: "Knight", chess.PAWN: "Pawn"}
GLYPH = {chess.KING: "♚\ufe0e", chess.QUEEN: "♛\ufe0e", chess.ROOK: "♜\ufe0e",
         chess.BISHOP: "♝\ufe0e", chess.KNIGHT: "♞\ufe0e", chess.PAWN: "♟\ufe0e"}
MAX_COUNT = {chess.QUEEN: 9, chess.ROOK: 10, chess.BISHOP: 10, chess.KNIGHT: 10, chess.PAWN: 16}
DEFAULT_COUNT = {chess.QUEEN: 1, chess.ROOK: 2, chess.BISHOP: 2, chess.KNIGHT: 2, chess.PAWN: 8}
MAX_TOTAL = 24  # ranks 1-3 for each side

ORTHO = [(1, 0), (-1, 0), (0, 1), (0, -1)]
DIAG = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def line_squares(sq, df, dr):
    f, r = chess.square_file(sq) + df, chess.square_rank(sq) + dr
    while 0 <= f < 8 and 0 <= r < 8:
        yield chess.square(f, r)
        f += df
        r += dr


def victim(board, s, color):
    """Enemy piece that is not a king (kings are immune to powers)."""
    p = board.piece_at(s)
    return p is not None and p.color != color and p.piece_type != chess.KING


# ----------------------------------------------------------------------------
# Powers.  fx(board, caster_square, color, cfg, target) -> {"remove": [...], "add": {sq: Piece}, "stun": n}
# ----------------------------------------------------------------------------
def fx_purple(board, sq, color, cfg, t):
    f = chess.square_file(sq)
    out = []
    for r in range(8):
        s = chess.square(f, r)
        p = board.piece_at(s)
        if s != sq and p and p.piece_type != chess.KING and (p.color != color or cfg["friendly_fire"]):
            out.append(s)
    return {"remove": out}


def fx_shrine(board, sq, color, cfg, t):
    return {"remove": [s for s in chess.SQUARES if s != sq and chess.square_distance(sq, s) <= 2
                       and victim(board, s, color)]}


def tg_clone(board, sq, color, cfg):
    return [s for s in chess.SQUARES if chess.square_distance(sq, s) == 1
            and board.piece_at(s) is None and chess.square_rank(s) not in (0, 7)]


def fx_clone(board, sq, color, cfg, t):
    return {"add": {t: chess.Piece(chess.PAWN, color)}}


def tg_pistol(board, sq, color, cfg):
    res = []
    for df, dr in ORTHO:
        for s in line_squares(sq, df, dr):
            p = board.piece_at(s)
            if p is None:
                continue
            if p.color != color and p.piece_type != chess.KING:
                res.append(s)
            break
    return res


def fx_single(board, sq, color, cfg, t):
    return {"remove": [t]}


def tg_beam(board, sq, color, cfg):
    return [s for s in chess.SQUARES if chess.square_distance(sq, s) == 1]


def fx_beam(board, sq, color, cfg, t):
    df = chess.square_file(t) - chess.square_file(sq)
    dr = chess.square_rank(t) - chess.square_rank(sq)
    return {"remove": [s for s in line_squares(sq, df, dr) if victim(board, s, color)]}


def tg_punch(board, sq, color, cfg):
    return [s for s in chess.SQUARES if s != sq and chess.square_distance(sq, s) <= 2 and victim(board, s, color)]


def fx_spin(board, sq, color, cfg, t):
    return {"remove": [s for s in chess.SQUARES if chess.square_distance(sq, s) == 1 and victim(board, s, color)]}


def tg_deathnote(board, sq, color, cfg):
    return [s for s in chess.SQUARES if victim(board, s, color)]


def fx_tsukuyomi(board, sq, color, cfg, t):
    return {"stun": 2}


def fx_rumbling(board, sq, color, cfg, t):
    return {"remove": [s for s in chess.SQUARES if victim(board, s, color)
                       and board.piece_at(s).piece_type == chess.PAWN]}


def fx_kagura(board, sq, color, cfg, t):
    out = []
    for df, dr in DIAG:
        out += [s for s in line_squares(sq, df, dr) if victim(board, s, color)]
    return {"remove": out}


@dataclass(frozen=True)
class Ability:
    name: str
    desc: str
    cooldown: int
    mode: str  # "self" = fires immediately, "target" = you click a highlighted square
    fx: Callable
    targets: Optional[Callable] = None


@dataclass(frozen=True)
class Char:
    icon: str
    series: str
    ability: Optional[Ability]


CHARS = {
    "Classic (no power)": Char("", "—", None),
    "Gojo Satoru": Char("🕶️", "Jujutsu Kaisen", Ability(
        "Hollow Purple", "Obliterates every piece on this piece's file (kings are immune).",
        6, "self", fx_purple)),
    "Sukuna": Char("👹", "Jujutsu Kaisen", Ability(
        "Malevolent Shrine", "Slashes every enemy piece within 2 squares.", 7, "self", fx_shrine)),
    "Naruto Uzumaki": Char("🍥", "Naruto", Ability(
        "Shadow Clone Jutsu", "Summon a pawn clone on an empty adjacent square.", 5, "target",
        fx_clone, tg_clone)),
    "Itachi Uchiha": Char("👁️", "Naruto", Ability(
        "Tsukuyomi", "Stockfish is frozen and skips its next 2 turns (breaks if you give check).",
        12, "self", fx_tsukuyomi)),
    "Monkey D. Luffy": Char("👒", "One Piece", Ability(
        "Gum-Gum Pistol", "Stretch and destroy the first enemy piece in a straight line (no moving).",
        4, "target", fx_single, tg_pistol)),
    "Goku": Char("🐉", "Dragon Ball", Ability(
        "Kamehameha", "Fire a beam in one of 8 directions, destroying every enemy piece on it.",
        7, "target", fx_beam, tg_beam)),
    "Saitama": Char("👊", "One Punch Man", Ability(
        "Serious Punch", "Destroy one enemy piece within 2 squares.", 3, "target", fx_single, tg_punch)),
    "Levi Ackerman": Char("⚔️", "Attack on Titan", Ability(
        "Spinning Slash", "Destroy all enemy pieces adjacent to this piece.", 4, "self", fx_spin)),
    "Eren Jaeger": Char("🦶", "Attack on Titan", Ability(
        "The Rumbling", "Crush every enemy pawn on the board.", 12, "self", fx_rumbling)),
    "Light Yagami": Char("📓", "Death Note", Ability(
        "Death Note", "Write a name: delete ANY one enemy piece (not the king).", 10, "target",
        fx_single, tg_deathnote)),
    "Tanjiro Kamado": Char("🔥", "Demon Slayer", Ability(
        "Hinokami Kagura", "Slash both diagonals, destroying all enemy pieces on them.", 6, "self", fx_kagura)),
}

DEFAULT_CHARS = {chess.KING: "Saitama", chess.QUEEN: "Gojo Satoru", chess.ROOK: "Goku",
                 chess.BISHOP: "Light Yagami", chess.KNIGHT: "Monkey D. Luffy", chess.PAWN: "Naruto Uzumaki"}


def char_of(cfg, piece_type) -> Char:
    return CHARS[cfg["chars"][piece_type]]


# ----------------------------------------------------------------------------
# Board setup from piece counts
# ----------------------------------------------------------------------------
STD_FILES = {chess.QUEEN: [3], chess.ROOK: [0, 7], chess.BISHOP: [2, 5], chess.KNIGHT: [1, 6]}
CENTER = [3, 4, 2, 5, 1, 6, 0, 7]


def place_side(counts, color):
    def sq(f, off):
        return chess.square(f, off if color == chess.WHITE else 7 - off)

    taken, out = set(), {}

    def put(f, off, pt):
        taken.add((f, off))
        out[sq(f, off)] = chess.Piece(pt, color)

    put(4, 0, chess.KING)
    for i in range(counts[chess.PAWN]):
        put(CENTER[i % 8], 1 if i < 8 else 2, chess.PAWN)
    overflow = []
    for pt in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
        n = counts[pt]
        for f in STD_FILES[pt][:n]:
            put(f, 0, pt)
        overflow += [pt] * max(0, n - len(STD_FILES[pt]))
    free = [(f, off) for off in (0, 1, 2) for f in CENTER if (f, off) not in taken]
    if len(overflow) > len(free):
        raise ValueError("Too many pieces for one side.")
    for pt, (f, off) in zip(overflow, free):
        put(f, off, pt)
    return out


def build_board(counts_us, counts_sf, us):
    for name, c in (("Your", counts_us), ("Stockfish's", counts_sf)):
        if 1 + sum(c.values()) > MAX_TOTAL:
            raise ValueError(f"{name} army is too big (max {MAX_TOTAL} pieces including the king).")
    b = chess.Board(None)
    white_counts, black_counts = (counts_us, counts_sf) if us == chess.WHITE else (counts_sf, counts_us)
    for s, p in {**place_side(white_counts, chess.WHITE), **place_side(black_counts, chess.BLACK)}.items():
        b.set_piece_at(s, p)
    b.turn = chess.WHITE
    b.castling_rights = 0
    if b.is_attacked_by(chess.WHITE, b.king(chess.BLACK)) or b.is_attacked_by(chess.BLACK, b.king(chess.WHITE)):
        raise ValueError("That starting position has a king in check. Add a few pawns or change the counts.")
    return b


# ----------------------------------------------------------------------------
# Powers: targets, simulation, application
# ----------------------------------------------------------------------------
def power_targets(b, src, us, cfg):
    """Valid targets for the power of the piece on src. Self-mode powers return [None]."""
    p = b.piece_at(src)
    if not p or p.color != us:
        return []
    ab = char_of(cfg, p.piece_type).ability
    if not ab:
        return []
    cands = [None] if ab.mode == "self" else ab.targets(b, src, us, cfg)
    out = []
    for t in cands:
        eff = ab.fx(b, src, us, cfg, t)
        if eff.get("remove") or eff.get("add") or eff.get("stun"):
            out.append(t)
    return out


def apply_eff(b, eff):
    for s in eff.get("remove", []):
        b.remove_piece_at(s)
    for s, p in eff.get("add", {}).items():
        b.set_piece_at(s, p)
    b.ep_square = None
    b.halfmove_clock = 0


def flip_turn(b):
    b.turn = not b.turn
    b.ep_square = None
    if b.turn == chess.WHITE:
        b.fullmove_number += 1


def simulate(b, src, target, us, cfg):
    """Apply a power on a copy. Returns (board, effect, ability) or None if it would expose our king."""
    ab = char_of(cfg, b.piece_at(src).piece_type).ability
    nb = b.copy(stack=False)
    eff = ab.fx(nb, src, us, cfg, target)
    apply_eff(nb, eff)
    flip_turn(nb)
    ksq = nb.king(us)
    if ksq is None or nb.is_attacked_by(not us, ksq):
        return None
    return nb, eff, ab


def has_escape(b, us, cfg, cd):
    for src, p in b.piece_map().items():
        if p.color == us and cd.get(p.piece_type, 1) == 0:
            for t in power_targets(b, src, us, cfg):
                if simulate(b, src, t, us, cfg):
                    return True
    return False


# ----------------------------------------------------------------------------
# Engine
# ----------------------------------------------------------------------------
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def find_stockfish(custom=""):
    for c in (custom, os.environ.get("STOCKFISH_PATH", ""), shutil.which("stockfish"),
              "/usr/games/stockfish", "/usr/bin/stockfish", "/usr/local/bin/stockfish", "./stockfish"):
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def material(b, color):
    return sum(VAL[p.piece_type] for p in b.piece_map().values() if p.color == color)


def fallback_move(b):
    """Tiny 2-ply material engine, only used if Stockfish isn't installed."""
    me, best, best_s = b.turn, None, -1e9
    for m in list(b.legal_moves):
        b.push(m)
        replies = list(b.legal_moves)
        if not replies:
            s = 1e6 if b.is_check() else 0
        else:
            s = 1e9
            for r in replies:
                b.push(r)
                s = min(s, material(b, me) - material(b, not me))
                b.pop()
        b.pop()
        s += random.random() * 0.1
        if s > best_s:
            best_s, best = s, m
    return best


def engine_move(b, cfg):
    fresh = chess.Board(b.fen())  # powers edit the board, so always send a fresh FEN
    path = find_stockfish(cfg["engine_path"])
    if path:
        try:
            with chess.engine.SimpleEngine.popen_uci(path) as eng:
                opts = {"Threads": 1, "Hash": 64}
                if cfg["elo"] and "UCI_Elo" in eng.options:
                    o = eng.options["UCI_Elo"]
                    opts.update({"UCI_LimitStrength": True, "UCI_Elo": max(o.min, min(o.max, cfg["elo"]))})
                eng.configure({k: v for k, v in opts.items() if k in eng.options})
                res = eng.play(fresh, chess.engine.Limit(time=cfg["think"]))
                return res.move, eng.id.get("name", "Stockfish")
        except Exception as e:  # noqa
            st.session_state.engine_error = str(e)
    return fallback_move(fresh), "Fallback mini-engine (Stockfish not found)"


# ----------------------------------------------------------------------------
# Game state
# ----------------------------------------------------------------------------
def new_game(cfg):
    try:
        b = build_board(cfg["counts_us"], cfg["counts_sf"], cfg["us"])
    except ValueError as e:
        return str(e)
    ss = st.session_state
    ss.board, ss.cfg = b, cfg
    ss.cd = {pt: cfg["open_cd"] for pt in PIECE_TYPES}
    ss.stun, ss.sel, ss.targeting, ss.target_squares = 0, None, None, []
    ss.power_fx = None
    ss.log, ss.over, ss.last, ss.msg = ["Game started. Good luck! 🍀"], None, None, ""
    ss.engine_name, ss.engine_error = None, None
    return None


def log(msg):
    st.session_state.log.append(msg)


def check_over():
    ss = st.session_state
    b, us = ss.board, ss.cfg["us"]
    if b.is_insufficient_material():
        ss.over = ("draw", "🤝 Draw — not enough material left.")
    elif b.halfmove_clock >= 150:
        ss.over = ("draw", "🤝 Draw — 75-move rule.")
    elif not any(b.generate_legal_moves()):
        if b.turn == us and has_escape(b, us, ss.cfg, ss.cd):
            return  # no legal move, but a power can still save you!
        if b.is_check():
            ss.over = ("loss", "💀 Checkmate — Stockfish wins.") if b.turn == us else \
                ("win", "🏆 Checkmate — YOU WIN! Plus ultra!")
        else:
            ss.over = ("draw", "🤝 Stalemate — draw.")


def finish_player_turn(used_pt=None, used_cd=0, new_stun=0):
    ss = st.session_state
    for pt in ss.cd:
        ss.cd[pt] = max(0, ss.cd[pt] - 1)
    if used_pt:
        ss.cd[used_pt] = used_cd
    if new_stun:
        ss.stun = new_stun
    ss.sel, ss.targeting, ss.target_squares = None, None, []
    check_over()
    if ss.over:
        return
    b = ss.board
    if ss.stun > 0:
        if b.is_check():
            ss.stun = 0
            log("👁️ Stockfish broke free of the genjutsu because you gave check!")
        else:
            ss.stun -= 1
            flip_turn(b)
            log("👁️ Stockfish is frozen and skips its turn.")
            check_over()


def legal_from(b, sq, promo):
    return {m.to_square: m for m in b.legal_moves
            if m.from_square == sq and m.promotion in (None, promo)}


def play_player_move(m):
    ss = st.session_state
    san = ss.board.san(m)
    ss.board.push(m)
    ss.last = (m.from_square, m.to_square)
    log(f"You: {san}")
    finish_player_turn()


def do_power(src, target):
    ss = st.session_state
    b, us = ss.board, ss.cfg["us"]
    res = simulate(b, src, target, us, ss.cfg)
    ss.targeting, ss.target_squares = None, []
    if res is None:
        ss.msg = "⚠️ That would leave your king in check — power cancelled."
        return
    nb, eff, ab = res
    pt = b.piece_at(src).piece_type
    gone = [f"{PT_NAME[b.piece_at(s).piece_type]} {chess.square_name(s)}" for s in eff.get("remove", [])]
    text = f"✨ {ss.cfg['chars'][pt]} used {ab.name}!"
    if gone:
        text += f" Destroyed: {', '.join(gone)}."
    if eff.get("add"):
        text += " A clone appears."
    if eff.get("stun"):
        text += " Stockfish is trapped in a genjutsu."
    log(text)
    affected = sorted(set([src] + list(eff.get("remove", [])) + list(eff.get("add", {}).keys())))
    ss.power_fx = {
        "icon": char_of(ss.cfg, pt).icon,
        "name": ab.name,
        "caster": src,
        "targets": affected,
    }
    ss.board = nb
    ss.last = (src, src)
    finish_player_turn(pt, ab.cooldown, eff.get("stun", 0))


def start_power(src):
    ss = st.session_state
    targets = power_targets(ss.board, src, ss.cfg["us"], ss.cfg)
    if not targets:
        return
    ab = char_of(ss.cfg, ss.board.piece_at(src).piece_type).ability
    if ab.mode == "self":
        do_power(src, None)
    else:
        ss.targeting, ss.target_squares = src, targets


def cancel_power():
    st.session_state.targeting = None
    st.session_state.target_squares = []


def on_square(sq):
    ss = st.session_state
    b, us = ss.board, ss.cfg["us"]
    if ss.over or b.turn != us:
        return
    ss.msg = ""
    if ss.targeting is not None:
        if sq in ss.target_squares:
            do_power(ss.targeting, sq)
        else:
            cancel_power()
        return
    if ss.sel is not None and ss.sel != sq:
        legal = legal_from(b, ss.sel, ss.cfg["promo"])
        if sq in legal:
            play_player_move(legal[sq])
            return
    p = b.piece_at(sq)
    ss.sel = sq if (p and p.color == us and ss.sel != sq) else None


# ----------------------------------------------------------------------------
# Sidebar: setup
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Game setup")
    side = st.radio("You play", ["White", "Black"], horizontal=True)

    st.subheader("🎭 Your anime team")
    names = list(CHARS)
    chosen = {}
    for pt in PIECE_TYPES:
        chosen[pt] = st.selectbox(PT_NAME[pt], names, index=names.index(DEFAULT_CHARS[pt]), key=f"char_{pt}")

    st.subheader("🔢 Piece counts (+ king)")
    h1, h2 = st.columns(2)
    h1.markdown("**You**")
    h2.markdown("**Stockfish**")
    counts_us, counts_sf = {}, {}
    for pt in PIECE_TYPES[1:]:
        c1, c2 = st.columns(2)
        counts_us[pt] = c1.number_input(PT_NAME[pt], 0, MAX_COUNT[pt], DEFAULT_COUNT[pt], key=f"us_{pt}")
        counts_sf[pt] = c2.number_input(PT_NAME[pt] + " ", 0, MAX_COUNT[pt], DEFAULT_COUNT[pt],
                                        key=f"sf_{pt}", label_visibility="hidden")

    st.subheader("🤖 Opponent")
    strength = st.radio("Stockfish strength", ["Full power (3400+)", "Limit Elo"])
    elo = st.slider("Elo", 1320, 3190, 2000, 10) if strength == "Limit Elo" else None
    think = st.slider("Think time per move (s)", 0.1, 5.0, 1.0, 0.1)
    engine_path = st.text_input("Stockfish path (optional)", "")

    st.subheader("✨ Rules")
    friendly = st.checkbox("Hollow Purple also destroys YOUR pieces on the file", value=False)
    open_cd = st.slider("Opening cooldown on all powers (turns)", 0, 10, 3)
    promo_name = st.selectbox("Pawn promotes to", ["Queen", "Rook", "Bishop", "Knight"])
    promo = {"Queen": chess.QUEEN, "Rook": chess.ROOK, "Bishop": chess.BISHOP, "Knight": chess.KNIGHT}[promo_name]

    start_clicked = st.button("🔄 Start new game", type="primary", use_container_width=True)

live_cfg = dict(us=chess.WHITE if side == "White" else chess.BLACK, chars=chosen,
                counts_us={pt: int(v) for pt, v in counts_us.items()},
                counts_sf={pt: int(v) for pt, v in counts_sf.items()},
                elo=elo, think=think, engine_path=engine_path.strip(), friendly_fire=friendly,
                open_cd=open_cd, promo=promo)

if start_clicked or "board" not in st.session_state:
    err = new_game(live_cfg)
    if err:
        st.sidebar.error(err)
        if "board" not in st.session_state:
            st.stop()

ss = st.session_state
b, cfg, us = ss.board, ss.cfg, ss.cfg["us"]

# ----------------------------------------------------------------------------
# Main UI
# ----------------------------------------------------------------------------
st.title("⚔️ Anime Chess")
st.caption(f"You (anime team) vs **{OPP_NAME}**")

if ss.over:
    kind, text = ss.over
    {"win": st.success, "loss": st.error, "draw": st.info}[kind](text)
elif b.turn == us:
    if not any(b.generate_legal_moves()):
        st.warning("You have no legal moves — use a power to escape!")
    else:
        st.info("🟢 Your turn" + (" — check!" if b.is_check() else ""))
else:
    st.info("🤔 Stockfish is thinking…")
if ss.msg:
    st.warning(ss.msg)

# --- what to highlight
sel = ss.sel
legal = legal_from(b, sel, cfg["promo"]) if (sel is not None and b.turn == us and not ss.over) else {}
tsq = set(ss.target_squares) if ss.targeting is not None else set()
preview = set()
if sel is not None and not ss.over and b.turn == us and ss.targeting is None:
    sp = b.piece_at(sel)
    if sp and sp.color == us and ss.cd[sp.piece_type] == 0:
        ab = char_of(cfg, sp.piece_type).ability
        if ab and ab.mode == "self" and power_targets(b, sel, us, cfg):
            preview = set(ab.fx(b, sel, us, cfg, None).get("remove", []))

# --- Chess.com-inspired board styling
css = ["""
.st-key-board{gap:0 !important;max-width:760px;margin:0 auto !important;}
.st-key-board [data-testid="stHorizontalBlock"]{gap:0 !important;flex-wrap:nowrap !important;}
.st-key-board [data-testid="stColumn"]{min-width:0 !important;flex:1 1 0 !important;width:auto !important;padding:0 !important;}
.st-key-board [data-testid="stVerticalBlock"]{gap:0 !important;}
.st-key-board [data-testid="stElementContainer"]{margin:0 !important;width:100% !important;}
.st-key-board [data-testid="stButton"]{width:100% !important;}
.st-key-board button{width:100% !important;aspect-ratio:1/1;height:auto !important;min-height:0 !important;
  padding:0 !important;border-radius:0 !important;border:0 !important;box-shadow:none !important;
  display:flex !important;align-items:center !important;justify-content:center !important;
  transition:filter .12s ease, transform .12s ease !important;}
.st-key-board button:hover{filter:brightness(1.08) !important;transform:scale(1.025);z-index:2;}
.st-key-board button p{font-size:clamp(24px,5.2vw,48px) !important;line-height:1 !important;
  margin:0 !important;color:inherit !important;font-weight:800 !important;
  -webkit-text-stroke:.35px rgba(20,25,30,.35);text-shadow:0 2px 2px rgba(0,0,0,.28),0 0 9px rgba(255,255,255,.28);}
.st-key-board button{overflow:visible !important;}
.st-key-board button:has(p){text-shadow:0 0 10px rgba(255,255,255,.18) !important;}
.st-key-board .board-coord{font-size:clamp(9px,1.3vw,12px);font-weight:700;
  color:#e8e8e8;text-align:center;padding:2px 0;line-height:1.2;}
.st-key-board [data-testid="stMarkdownContainer"]{padding:0 !important;}
@keyframes animePowerFlash {
  0% { opacity:0; transform:scale(.45) rotate(-8deg); filter:brightness(1); }
  18% { opacity:1; transform:scale(1.12) rotate(3deg); filter:brightness(2.2); }
  42% { transform:scale(.96) rotate(-2deg); filter:brightness(1.5); }
  70% { transform:scale(1.04); filter:brightness(1.25); }
  100% { opacity:1; transform:scale(1); filter:brightness(1); }
}
@keyframes animeSquarePulse {
  0%,100% { box-shadow:inset 0 0 0 0 rgba(255,255,255,0); }
  35% { box-shadow:inset 0 0 0 6px rgba(255,255,255,.95), inset 0 0 24px 8px rgba(167,139,250,.95); }
}
@keyframes animeFigureCast {
  0% { transform:translateY(0) scale(1) rotate(0); filter:drop-shadow(0 0 0 transparent); }
  18% { transform:translateY(-13px) scale(1.35) rotate(-9deg); filter:drop-shadow(0 0 9px #fff) drop-shadow(0 0 18px #a855f7); }
  42% { transform:translateY(2px) scale(.92) rotate(8deg); filter:drop-shadow(0 0 14px #38bdf8); }
  68% { transform:translateY(-5px) scale(1.14) rotate(-4deg); filter:drop-shadow(0 0 13px #c084fc); }
  100% { transform:translateY(0) scale(1) rotate(0); filter:drop-shadow(0 0 5px #a78bfa); }
}
@keyframes animeFigureImpact {
  0%,100% { transform:scale(1); filter:brightness(1); }
  30% { transform:scale(1.28) rotate(5deg); filter:brightness(2.1) drop-shadow(0 0 10px #fff); }
  65% { transform:scale(.88) rotate(-5deg); filter:brightness(1.6) drop-shadow(0 0 12px #a855f7); }
}
.power-banner {
  max-width:760px; margin:10px auto 14px; padding:16px 18px; border-radius:14px;
  text-align:center; color:white; font-size:clamp(18px,3vw,26px); font-weight:800;
  background:linear-gradient(110deg,#26134d,#6d28d9,#b91c1c,#26134d);
  background-size:250% 100%; animation:animePowerFlash 1.15s ease-out both;
  box-shadow:0 0 28px rgba(139,92,246,.65);
}
.power-banner small { display:block; font-size:12px; font-weight:600; opacity:.9; margin-top:4px; }

"""]

last = set(ss.last) if ss.last else set()
for s in chess.SQUARES:
    f, r = chess.square_file(s), chess.square_rank(s)
    # Chess.com-style green and cream squares.
    dark = (f + r) % 2 == 0
    bg = "#779952" if dark else "#ebecd0"
    if s in last:
        bg = "#baca44" if dark else "#f5f682"
    if s in preview:
        bg = "#e7a84b"
    if s in tsq:
        bg = "#a78bfa"
    if s in legal:
        bg = "#d96b62" if b.piece_at(s) else "#779952"
    if s == sel:
        bg = "#f6f669"
    p = b.piece_at(s)
    col = "#fffdf2" if (p and p.color == chess.WHITE) else "#171717"
    shadow = "0 2px 3px #202020,0 0 2px #202020" if (p and p.color == chess.WHITE) else "0 1px 1px #fff"
    sel_css = f".st-key-sq_{s} button,.st-key-sq_{s} button:hover,.st-key-sq_{s} button:focus,.st-key-sq_{s} button:active"
    css.append(f"{sel_css}{{background:{bg} !important;color:{col} !important;text-shadow:{shadow};}}")
    if ss.power_fx and s in ss.power_fx["targets"]:
        css.append(f".st-key-sq_{s} button{{animation:animeSquarePulse 1.25s ease-out both !important;}}")
        if s == ss.power_fx.get("caster"):
            css.append(f".st-key-sq_{s} button p{{display:inline-block !important;transform-origin:center bottom;animation:animeFigureCast 1.35s cubic-bezier(.2,.8,.2,1) both !important;}}")
        elif b.piece_at(s):
            css.append(f".st-key-sq_{s} button p{{display:inline-block !important;animation:animeFigureImpact 1.1s ease-out both !important;}}")

st.markdown("<style>" + "\n".join(css) + "</style>", unsafe_allow_html=True)


def label_for(s):
    p = b.piece_at(s)
    if not p:
        return "●" if (s in legal or s in tsq) else "\u2800"
    g = GLYPH[p.piece_type]
    # Your pieces show their selected anime character next to the chess-piece symbol.
    # Stockfish keeps the standard black chess glyphs.
    if p.color == us:
        # Character emoji + chess silhouette: the anime avatar is the visible identity of your piece.
        return f"{char_of(cfg, p.piece_type).icon} {g}"
    return g


if ss.power_fx:
    st.markdown(
        f"<div class='power-banner'>{ss.power_fx['icon']} &nbsp; {ss.power_fx['name'].upper()}! "
        f"<small>ANIME POWER ACTIVATED</small></div>",
        unsafe_allow_html=True,
    )

ranks = range(7, -1, -1) if us == chess.WHITE else range(8)
files = range(8) if us == chess.WHITE else range(7, -1, -1)
with st.container(key="board"):
    for r in ranks:
        cols = st.columns([0.22] + [1] * 8)
        cols[0].markdown(f"<div class='board-coord'>{r + 1}</div>", unsafe_allow_html=True)
        for c, f in zip(cols[1:], files):
            s = chess.square(f, r)
            c.button(label_for(s), key=f"sq_{s}", on_click=on_square, args=(s,))
    bottom = st.columns([0.22] + [1] * 8)
    for c, f in zip(bottom[1:], files):
        c.markdown(f"<div class='board-coord'>{chess.FILE_NAMES[f]}</div>", unsafe_allow_html=True)
st.caption("🟢 Legal move  ·  🔴 Capture  ·  🟣 Power target  ·  🟡 Last move / selected square")
# The CSS animation has been emitted for this render; clear the event for future reruns.
ss.power_fx = None
# --- power panel
if ss.targeting is not None:
    tp = b.piece_at(ss.targeting)
    ab = char_of(cfg, tp.piece_type).ability
    st.info(f"✨ **{ab.name}** — pick a 🟪 purple square.")
    st.button("Cancel power", on_click=cancel_power)
elif sel is not None and b.piece_at(sel) and b.piece_at(sel).color == us and not ss.over:
    sp = b.piece_at(sel)
    ch = char_of(cfg, sp.piece_type)
    name = cfg["chars"][sp.piece_type]
    st.markdown(f"**{ch.icon} {name}** · {PT_NAME[sp.piece_type]} · _{ch.series}_")
    if ch.ability:
        ab = ch.ability
        st.caption(f"**{ab.name}:** {ab.desc}")
        cdv = ss.cd[sp.piece_type]
        if b.turn != us:
            pass
        elif cdv > 0:
            st.caption(f"⏳ Ready in {cdv} turn(s)")
        elif power_targets(b, sel, us, cfg):
            st.button(f"✨ Use {ab.name}", on_click=start_power, args=(sel,), type="primary")
        else:
            st.caption("No valid targets right now.")

# --- info panels
with st.expander("⏳ Powers & cooldowns", expanded=False):
    for pt in PIECE_TYPES:
        ch = char_of(cfg, pt)
        if ch.ability:
            cdv = ss.cd[pt]
            st.markdown(f"{ch.icon} **{cfg['chars'][pt]}** ({PT_NAME[pt]}) — {ch.ability.name}: "
                        f"{'✅ ready' if cdv == 0 else f'⏳ {cdv} turn(s)'} · cooldown {ch.ability.cooldown}")
        else:
            st.markdown(f"{GLYPH[pt]} {PT_NAME[pt]} — classic")
    st.caption("Using a power costs your whole turn. Cooldowns are shared by all pieces of the same type. "
               "Kings are immune to powers.")

with st.expander("📜 Move log"):
    for line in reversed(ss.log[-40:]):
        st.write(line)

with st.expander("📖 Character guide"):
    for n, ch in CHARS.items():
        if ch.ability:
            st.markdown(f"{ch.icon} **{n}** ({ch.series}) — **{ch.ability.name}** "
                        f"(cd {ch.ability.cooldown}): {ch.ability.desc}")

if ss.engine_name:
    st.caption(f"Engine in use: {ss.engine_name}")
if ss.engine_error:
    st.caption(f"⚠️ Engine error: {ss.engine_error}")

# --- Stockfish's turn (runs after the board has been drawn so you see your move first)
if not ss.over and b.turn != us:
    with st.spinner("Stockfish is thinking…"):
        mv, ename = engine_move(b, cfg)
    ss.engine_name = ename
    if mv is not None:
        san = b.san(mv)
        b.push(mv)
        ss.last = (mv.from_square, mv.to_square)
        log(f"Stockfish: {san}")
    check_over()
    st.rerun()