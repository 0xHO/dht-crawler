#!/usr/bin/env python3
"""Enrich seeds with **external work IDs + metadata** (IMDb / Wikidata).

Design -- the load-bearing rule
--------------------------------
The LLM only **proposes candidate external IDs**; it never writes a byte of the
final metadata.  Every proposed `tt…` / `Q…` id is re-fetched from the external
source in this run and verified before anything is stored:

    seed name --LLM--> candidate ids --script fetches--> canonical external record
                  |                                                  |
                  +---- title/year guess used ONLY as --------------+
                          the verification evidence

Everything written to MySQL comes from the fetched payload (title, year, poster,
work type, canonical id, source URL).  The LLM's guesses are used only to score
`match_grade` and to reject candidates that do not agree with the seed:

    A  external title matches the seed name / guess AND the year agrees (±1)
    A  the fetched record's title agrees with the seed file name itself
       (best-direction token coverage >= TITLE_A with a two-token floor, fuzzy
       on plurals/possessives) and
       no hint contradicts -> the seed itself proves the link
    B  no contradiction, and the LLM guess agrees with the fetch (>= TITLE_A)
       while the seed file name does not corroborate it, or the seed has no
       latin tokens to compare against -> stored as a link to be reviewed,
       never as a confident one.  Measured 2026-12-21: seed
       `韩国美女群Morning.Musume.-.The.Manpower.MV.vob` got `imdb:tt0111161`
       ("The Shawshank Redemption", 1994) because the LLM's own guess agreed
       with the fetch 100 % while the seed had nothing to do with it — a
       self-consistent hallucination must not earn grade A.
    -  dropped: the fetched year contradicts the hints, a >= 2-token guess
       shares < TITLE_CONTRADICT with the fetched title, or neither side
       reaches TITLE_A -> no row written

Measured against this host on 2026-12-21:
  * `https://v2.sg.media-imdb.com/suggestion/x/<query>.json` -- reachable
    (HTTP 200, ~2-6 s).  Queried with an IMDb id it returns that exact title;
    an id that does not resolve appears only as fuzzy neighbours, so "no entry
    with that exact id" = unresolvable candidate (hallucinated / retired id).
    The endpoint exposes `l` (title), `y` / `tl` / `yr` (year), `q` / `qid`
    (kind), `i.imageUrl` (poster), `s` (cast summary).  It has no genres, plot
    or country, so `genres_json`, `description_*`, `country`, `original_lang`
    stay NULL for `source = 'imdb'`.
    Two measured behaviours shape the scorer:  `tvEpisode` entries answer with
    placeholder titles (`Episode #11.40`, `Remote Location`, `Episode dated 23
    November 2007`, `Xavier and the Bully Part 1/2`) so their title coverage is
    0 and they are dropped even when the id is genuinely real;  and `y` is a
    **franchise-span** year on franchise entries (`The Transformers` y=1984
    returned for a 2007 seed), so a seed year that disagrees marks the link
    unproven rather than treating it as a contradiction.  Latency measured 2-6
    s typical, but 2 of the first 12 lookups hit a read/handshake timeout,
    hence `IMDB_TIMEOUT = 30` plus one retry inside `fetch_imdb()`.
  * `https://www.wikidata.org/w/api.php` and `https://en.wikipedia.org` --
    **unreachable** from this host (HTTP 000 after 10 s).  `fetch_wikidata()` is
    implemented (wbgetentities: en/zh/ja labels, descriptions, P577 year,
    P135 genres, P31 work type, P495/P407 Q-ids, P18 poster) and degrades
    gracefully: the first network failure marks Wikidata unavailable for the
    rest of the run, its candidates are skipped, and the reason is counted in
    the stats.  Tested live 2026-12-21: the first lookup raised `wikidata
    unreachable: URLError: _ssl.c:1063: The handshake operation timed out`, and
    after that the run skipped every Wikidata candidate without crashing.

Tables written (existing schema, never altered by this script):
  * `work_metadata`         (PK `source, external_id`)               -- upsert
  * `torrent_external_refs` (PK `info_hash, source, external_id`)   -- upsert

Seed selection: `torrents` JOIN `torrent_classifications`, `content_class = 0`
(non_adult; code map `content_class: {0: non_adult, 1: adult, 2: unknown,
3: quarantine}` from `dht-classification/spec.yml`) and `non_adult_type` in
movie(3), tv_show(2), anime(1), music(4), ebook(6), audiobook(5), comic(7).
`torrents.content_class` mirrors `torrent_classifications.content_class`
(measured: 0 disagreements), so the classification table is the authority.
Processing walks `info_hash` ascending and skips seeds that already carry a link
for the selected source in `torrent_external_refs`.

Measured 2026-12-21
-------------------
* All 536,408 `content_class = 0` rows in the target types carry
  `confidence = 0`, so any `--min-confidence` above 0 selects nothing today;
  keep it at 0 until the classifier stores calibrated values.
* The local model names titles and years well but invents IMDb ids: across 17
  distinct seeds it proposed an id for 12 and only one (Spirited Away ->
  `tt0245429`) resolved to the right work, so dropped-by-verify dominates --
  which is exactly why the id is fetched instead of trusted.  Wrong ids it
  returned for plausible guesses: `tt13419884` -> `Episode #11.40`,
  `tt0116841` -> `Layin' Low` (1996), `tt0411081` -> `Agadez nomade FM` (2004),
  `tt15768178` -> `Theory of Nothing` (2021).
* The two-token floor costs recall: `tt0133093` was exactly right for
  `The.Matrix.1999.1080p.BluRay...`, but `The Matrix` has one non-stop token,
  so the link is dropped instead of written as A.
* Cost is 4-8 s per seed (one LLM call + one IMDb lookup), so the 536k-seed
  backlog is about 30 days of serial work: run it in slices with `--state-file`,
  never in one pass.
* Grade B rows have no corroboration from the file name -- review them before
  treating them as ground truth; grade A rows matched the file name itself.

Usage
-----
    # look at the first three eligible seeds, change nothing
    python3 scripts/producer/external_id_enricher.py --dry-run --limit 3

    # real IMDb-only run: 200 seeds, flush every 20 rows
    python3 scripts/producer/external_id_enricher.py --limit 200 --batch 20 \\
        --run-id 20261221T1300Z

    # resumable long run: --state-file records every examined seed, the next
    # run resumes from the last examined info_hash
    python3 scripts/producer/external_id_enricher.py --all \\
        --state-file tmp/enrich_imdb.jsonl

    # Wikidata instead of IMDb (unreachable here -> graceful degrade)
    python3 scripts/producer/external_id_enricher.py --source wikidata --limit 5

Endpoint/model overrides (flag > env > default):
    --base-url / DSH_LLM_BASE_URL   default http://127.0.0.1:8080/v1
    --model    / DSH_LLM_MODEL      default qwen3.8-flash-next-iq2_xs
    --api-key  / DSH_LLM_API_KEY    default x

Limits worth knowing
  * LLM calls are serial (one per seed, temperature 0, thinking disabled,
    120 s timeout) and dominate the wall clock at ~20-30 s each; `--limit` is
    the cost control, `--all` removes it.
  * Without `--state-file`, seeds whose candidates all fail verification leave
    no row in `torrent_external_refs`, so a later run asks the LLM about them
    again; the JSONL ledger is what makes them skippable.
  * `IMDb` ids come from the LLM's memory; verification drops most invented
    ids, but a plausible-but-wrong id that shares title words can still land as
    grade B -- audit `match_grade = 'B'` rows before using them downstream.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402  (MySQL through `docker exec` of the mysql CLI)

# ---------------------------------------------------------------------------
# Endpoints, defaults, thresholds
# ---------------------------------------------------------------------------
DEFAULT_LLM_BASE_URL = os.environ.get("DSH_LLM_BASE_URL", "http://127.0.0.1:8080/v1")
DEFAULT_LLM_MODEL = os.environ.get("DSH_LLM_MODEL", "qwen3.8-flash-next-iq2_xs")
DEFAULT_LLM_API_KEY = os.environ.get("DSH_LLM_API_KEY", "x")
LLM_TIMEOUT = 120.0            # seconds, per spec
IMDB_TIMEOUT = 30.0            # 2-6 s typical, but 2 of 12 lookups timed out
IMDB_RETRIES = 1               # one retry on a transient CDN timeout
WD_TIMEOUT = 15.0              # endpoint unreachable here -> fail fast
IMDB_SLEEP = 0.5               # polite pause between suggestion lookups
USER_AGENT = "dht-crawler-external-id-enricher/1.0 (local crawler lab)"

IMDB_SUGGESTION_URL = "https://v2.sg.media-imdb.com/suggestion/x/{q}.json"
IMDB_TITLE_URL = "https://www.imdb.com/title/{imdb_id}/"
WIKIDATA_API_URL = "https://www.wikidata.org/w/api.php"
WIKIDATA_ENTITY_URL = "https://www.wikidata.org/wiki/{qid}"
COMMONS_FILE_URL = "https://commons.wikimedia.org/wiki/Special:FilePath/{name}?width=600"

IMDB_ID_RE = re.compile(r"^\s*(tt\d{6,8})\s*$", re.I)
WIKIDATA_ID_RE = re.compile(r"^\s*(Q\d{1,16})\s*$", re.I)

NON_ADULT = 0                          # content_class code
TARGET_TYPES = (3, 2, 1, 4, 6, 5, 7)   # movie tv_show anime music ebook audiobook comic
TYPE_LABELS: dict[int, str] = {
    1: "anime", 2: "tv_show", 3: "movie", 4: "music", 5: "audiobook",
    6: "ebook", 7: "comic", 8: "software", 9: "game", 10: "course",
    11: "images", 12: "data", 13: "other",
}
IMDB_KIND_TO_WORK_TYPE: dict[str, str] = {
    "movie": "movie", "feature": "movie", "tvSeries": "tv_series",
    "tvMiniSeries": "tv_miniseries", "tvEpisode": "tv_episode",
    "tvSpecial": "tv_special", "documentary": "documentary",
    "videoGame": "video_game", "video": "video", "short": "short_film",
}
# Deliberately tiny: unknown P31 values stay NULL instead of being guessed.
WIKIDATA_P31_TO_WORK_TYPE: dict[str, str] = {
    "Q11424": "movie", "Q245314": "anime", "Q5398477": "tv_series",
    "Q15743402": "tv_series", "Q11073198": "tv_miniseries",
    "Q1251671": "tv_episode", "Q484857": "video_game",
}

TITLE_A = 0.70                 # token coverage required for grade A
TITLE_CONTRADICT = 0.45        # below this a real guess contradicts the fetch
YEAR_TOL = 1                   # years within +/-1 count as agreeing
MAX_CANDIDATES = 3             # per seed, ordered by the LLM's own confidence
MAX_NAME_CHARS = 240

COLUMN_MAX: dict[str, int] = {
    "external_id": 255, "title_en": 512, "title_zh": 512, "title_ja": 512,
    "original_title": 512, "description_zh": 1000, "description_en": 1000,
    "work_type": 32, "country": 128, "original_lang": 64, "imdb_id": 32,
    "poster_url": 1024, "source_url": 1024, "external_url": 1024,
    "enrich_run_id": 32, "match_method": 32,
}
MATCH_METHOD_IMDB = "llm_id+verify"
MATCH_METHOD_WIKIDATA = "llm_id+verify_wd"

# Release-scene noise and codec words: they are not part of a work's title, so
# they are dropped before title comparison (otherwise they only hurt precision).
NOISE_PATTERNS = [
    re.compile(r"[-–—]\s*(?:www\.[^\s]+|RARBG\S*|TGx?|EMBER|SMOKY|YTS(?:[A-Z]{2})?)\s*$", re.I),
    re.compile(
        r"\[(?:www\.[^\]]+|[^\]]{0,40}\[[^\]]*\][^\]]*"
        r"|[A-Za-z][A-Za-z0-9+-]{1,20}\][^\]]*"
        r"|anidb\d*(?:[-\s]\w*)?|iilibili\S*)\]", re.I),
    re.compile(r"\[[0-9a-f]{6,12}\]", re.I),
]
STOP_TOKENS = {
    "the", "a", "an", "le", "la", "les", "il", "lo", "un", "une", "el", "los",
    "las", "der", "die", "das", "den", "de", "of", "and", "y", "et", "to", "in",
    "on", "for", "with", "vs", "at", "from", "its",
}
QUALITY_TOKENS = {
    "bluray", "blu", "ray", "brrip", "hdrip", "dvdrip", "dvdscr", "screener",
    "webrip", "webdl", "web", "hdtv", "hdcam", "cam", "ts", "tc", "md", "hd",
    "fhd", "uhd", "4k", "hevc", "x264", "x265", "264", "265", "h264", "h265",
    "avc", "aac", "ac3", "dts", "dtshd", "atmos", "truehd", "10bit", "8bit",
    "mkv", "avi", "mp4", "vob", "flac", "tsm", "multi", "multisub", "multiaudio",
    "dual", "audio", "subs", "sub", "subbed", "subbed", "proper", "repack",
    "unrated", "extended", "imax", "remux", "mux", "1920", "1080", "1280",
    "720", "576", "480", "360", "240", "s01", "s02", "s03", "s04", "s05",
    "s06", "s07", "s08", "s09", "s10", "e01", "e02", "e03", "e04", "e05",
    "e06", "e07", "e08", "e09", "e10", "season", "serie", "series", "temporada",
    "staffel", "episode", "1080p", "720p", "2160p", "4k2160",
}
RESOLUTION_ADJ = {"x", "p", "i"}
YEAR_MIN, YEAR_MAX = 1850, 2039

# MySQL scan template.  Measured plan (MySQL 8.9): index-ordered scan on
# torrents PRIMARY with no filesort, eq_ref join into torrent_classifications,
# and a "Not exists" anti-join on torrent_external_refs' PK -- 0.1-0.4 s a page
# over 2.9 M torrents.  Plain `NOT EXISTS` cost 33 s because the optimizer
# materialised a temp table and sorted, hence FORCE INDEX + STRAIGHT_JOIN here.
SCAN_SQL = """SELECT HEX(t.info_hash) AS info_hash, t.name, t.extension,
       c.non_adult_type, c.confidence
FROM torrents t FORCE INDEX (PRIMARY)
STRAIGHT_JOIN torrent_classifications c ON c.info_hash = t.info_hash
LEFT JOIN torrent_external_refs r
       ON r.info_hash = t.info_hash AND r.source = '{source}'
WHERE c.content_class = {non_adult}
  AND c.non_adult_type IN ({types})
  AND r.info_hash IS NULL
  {cursor}{min_conf}
ORDER BY t.info_hash
LIMIT {page};"""

WORK_METADATA_COLUMNS = (
    "source", "external_id", "title_en", "title_zh", "title_ja", "original_title",
    "description_zh", "description_en", "release_year", "work_type", "country",
    "original_lang", "genres_json", "imdb_id", "poster_url", "source_url",
    "enrich_run_id",
)
REFS_COLUMNS = ("info_hash", "source", "external_id", "external_url",
                "match_grade", "match_method", "enrich_run_id")
# Keep previously known facts: COALESCE so a thinner later fetch never NULLs a
# populated column; grade A, once earned, is never downgraded to B.
WORK_METADATA_UPDATE = (
    "ON DUPLICATE KEY UPDATE "
    "title_en = COALESCE(VALUES(`title_en`), `title_en`), "
    "title_zh = COALESCE(VALUES(`title_zh`), `title_zh`), "
    "title_ja = COALESCE(VALUES(`title_ja`), `title_ja`), "
    "original_title = COALESCE(VALUES(`original_title`), `original_title`), "
    "description_zh = COALESCE(VALUES(`description_zh`), `description_zh`), "
    "description_en = COALESCE(VALUES(`description_en`), `description_en`), "
    "release_year = COALESCE(VALUES(`release_year`), `release_year`), "
    "work_type = COALESCE(VALUES(`work_type`), `work_type`), "
    "country = COALESCE(VALUES(`country`), `country`), "
    "original_lang = COALESCE(VALUES(`original_lang`), `original_lang`), "
    "genres_json = COALESCE(VALUES(`genres_json`), `genres_json`), "
    "imdb_id = COALESCE(VALUES(`imdb_id`), `imdb_id`), "
    "poster_url = COALESCE(VALUES(`poster_url`), `poster_url`), "
    "source_url = VALUES(`source_url`), "
    "enrich_run_id = VALUES(`enrich_run_id`), "
    "fetched_at = CURRENT_TIMESTAMP(6)"
)
REFS_UPDATE = (
    "ON DUPLICATE KEY UPDATE "
    "external_url = VALUES(`external_url`), "
    "match_grade = IF(VALUES(`match_grade`) = 'A', 'A', `match_grade`), "
    "match_method = VALUES(`match_method`), "
    "enrich_run_id = VALUES(`enrich_run_id`)"
)


class WikidataUnavailable(RuntimeError):
    """Wikidata API cannot be reached (timeout / DNS / connection refused)."""


# ---------------------------------------------------------------------------
# Value types
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Seed:
    info_hash: str                 # 40-char uppercase hex
    name: str
    extension: str | None
    non_adult_type: int


@dataclass(frozen=True)
class Candidate:
    source: str                    # 'imdb' | 'wikidata'
    external_id: str               # canonical form: tt… lower / Q… upper
    confidence: float


@dataclass
class ExternalRecord:
    """Metadata taken from the external source -- never from the LLM."""
    source: str
    external_id: str
    url: str
    titles: dict[str, str] = field(default_factory=dict)   # keys en / zh / ja
    year: int | None = None
    work_type: str | None = None
    genres: list[str] | None = None
    country: str | None = None
    original_lang: str | None = None
    imdb_id: str | None = None
    poster_url: str | None = None
    description_zh: str | None = None
    description_en: str | None = None


@dataclass(frozen=True)
class Verified:
    rec: ExternalRecord
    grade: str                     # 'A' | 'B'
    sim_guess: float               # fetched record vs the LLM title hint
    sim_seed: float                # fetched record vs the cleaned seed file name
    method: str


@dataclass(frozen=True)
class LlmGuess:
    title: str | None
    year: int | None
    reason: str


@dataclass(frozen=True)
class Config:
    base_url: str
    model: str
    api_key: str
    source: str                    # 'imdb' | 'wikidata' | 'both'
    max_tokens: int
    dry_run: bool


@dataclass
class RunState:
    seen: set[str] = field(default_factory=set)   # examined hashes (from ledger)
    wikidata_dead: bool = False


@dataclass
class Outcome:
    """Ledger line for one seed; `verified` is set only when rows were buffered."""
    info_hash: str
    outcome: str                   # verified_A / verified_B / no_candidate / ...
    detail: str = ""
    verified: Verified | None = None

    def as_record(self, run_id: str) -> dict[str, Any]:
        rec: dict[str, Any] = {"info_hash": self.info_hash, "outcome": self.outcome,
                               "run_id": run_id}
        if self.detail:
            rec["detail"] = self.detail
        if self.verified is not None:
            rec["source"] = self.verified.rec.source
            rec["external_id"] = self.verified.rec.external_id
            rec["sim_guess"] = round(self.verified.sim_guess, 3)
            rec["sim_seed"] = round(self.verified.sim_seed, 3)
            rec["method"] = self.verified.method
        return rec


# ---------------------------------------------------------------------------
# Text normalisation and deterministic matching
# ---------------------------------------------------------------------------
def clean_title(name: str) -> str:
    """Strip trailing site / scene noise from a release name."""
    out = name.strip()
    for _ in range(2):
        for pat in NOISE_PATTERNS:
            out = pat.sub(" ", out)
        out = re.sub(r"\s+", " ", out).strip()
    return out.strip(" -–—[]()")


def tokenize(text: str) -> set[str]:
    """Lowercase word tokens; stop words, codec words and single letters dropped."""
    out: set[str] = set()
    for tok in re.findall(r"[a-z0-9]+", text.lower()):
        if len(tok) < 2 or tok in STOP_TOKENS or tok in QUALITY_TOKENS:
            continue
        out.add(tok)
    return out


def fuzzy_eq(a: str, b: str) -> bool:
    """Token equality tolerant of plurals / possessives (charlie vs charlies)."""
    if a == b:
        return True
    if len(a) >= 5 and len(b) >= 5:
        longer, shorter = (a, b) if len(a) >= len(b) else (b, a)
        return longer.startswith(shorter) and len(longer) - len(shorter) <= 2
    return False


def token_coverage(a: set[str], b: set[str]) -> float:
    """Share of A's tokens having a fuzzy twin in B; 0.0 when either side is empty."""
    if not a or not b:
        return 0.0
    hits = sum(1 for x in a if any(fuzzy_eq(x, y) for y in b))
    return hits / len(a)


def token_agreement(a: set[str], b: set[str]) -> float:
    """Best-direction coverage between two token sets, zero below two fuzzy hits.

    Directed either way on purpose: a release name carrying year and codec
    tokens must not be punished for them, so `The Shawshank Redemption` inside
    `The.Shawshank.Redemption.1994.1080p.BluRay.x264-RARBG` still scores 1.0.
    The two-token floor stops single-word titles like `Halloween` from
    "agreeing" with anything, so a one-word title can never reach grade A on
    token overlap alone.
    """
    if not a or not b:
        return 0.0
    pairs = sum(1 for x in a if any(fuzzy_eq(x, y) for y in b))
    pairs = max(pairs, sum(1 for x in b if any(fuzzy_eq(x, y) for y in a)))
    if pairs < 2:
        return 0.0
    return max(token_coverage(a, b), token_coverage(b, a))


def years_in(text: str) -> set[int]:
    """Publication-year candidates only; resolution numbers (1920x1080) rejected."""
    toks = re.findall(r"[a-z0-9]+", text.lower())
    out: set[int] = set()
    for i, tok in enumerate(toks):
        if not re.fullmatch(r"\d{4}", tok):
            continue
        prev = toks[i - 1] if i > 0 else ""
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if prev in RESOLUTION_ADJ or nxt in RESOLUTION_ADJ:
            continue
        value = int(tok)
        if YEAR_MIN <= value <= YEAR_MAX:
            out.add(value)
    return out


def year_verdict(ext_year: int | None, llm_year: int | None,
                 seed_years: set[int]) -> tuple[str, bool]:
    """Return ('match' | 'mismatch' | 'unknown', year_unproven).

    Only the LLM hint can force 'mismatch'. A year printed in the file name that
    the external record does not back is `year_unproven`, not a contradiction:
    IMDb's `y` is a franchise span on franchise entries (`The Transformers`
    y=1984 came back for a 2007 seed), so disagreeing with the name alone must
    not throw away an otherwise corroborated link.
    """
    unproven = bool(seed_years)
    if ext_year is None:
        return "unknown", unproven
    if any(abs(ext_year - y) <= YEAR_TOL for y in seed_years):
        return "match", False
    if llm_year is not None and abs(ext_year - llm_year) <= YEAR_TOL:
        return "match", unproven
    if llm_year is not None:
        return "mismatch", unproven
    return "unknown", unproven


@dataclass(frozen=True)
class Grade:
    grade: str | None              # 'A' | 'B' | None (None = write nothing)
    sim_guess: float               # fetched record vs the LLM title hint
    sim_seed: float                # fetched record vs the cleaned seed file name
    year_conflict: bool
    guess_conflict: bool
    year_unproven: bool = False    # a year in the name the record does not back


def grade_candidate(ext: ExternalRecord, guess: LlmGuess,
                    seed: Seed) -> Grade:
    """Deterministic grade: fetched external record vs seed file name + LLM hint.

    The hint is evidence, never an authority: it can veto a link by contradicting
    the fetch, but hint-plus-fetch agreement alone earns only grade B — grade A
    needs the seed file name itself to corroborate. Measured 2026-12-21, a seed
    named `韩国美女群Morning.Musume.-.The.Manpower.MV.vob` was linked to
    `imdb:tt0111161` ("The Shawshank Redemption") because the LLM's own guess
    agreed with the fetch 100 % while the seed had nothing to do with it.
    """
    ext_tokens: set[str] = set()
    for title in ext.titles.values():
        ext_tokens |= tokenize(title)
    if not ext_tokens:
        return Grade(None, 0.0, 0.0, False, False)
    seed_tokens = tokenize(clean_title(seed.name))
    guess_tokens = tokenize(guess.title) if guess.title else set()
    sim_guess = token_agreement(ext_tokens, guess_tokens) if guess_tokens else 0.0
    # With no latin tokens in the name there is nothing to corroborate against,
    # so the seed side mirrors the hint side and can never reach A on its own.
    sim_seed = token_agreement(ext_tokens, seed_tokens) if seed_tokens else sim_guess
    verdict, year_unproven = year_verdict(ext.year, guess.year, years_in(seed.name))
    # A hint of >= 2 tokens sharing almost nothing with the fetched title is a
    # real contradiction; a reply that gave no title_guess at all is not.
    guess_conflict = (len(guess_tokens) >= 2 and len(ext_tokens) >= 2
                      and sim_guess < TITLE_CONTRADICT)
    if verdict == "mismatch" or guess_conflict:
        return Grade(None, sim_guess, sim_seed, verdict == "mismatch",
                     guess_conflict, year_unproven)
    if sim_seed >= TITLE_A:
        grade = "A" if seed_tokens else "B"
    elif sim_guess >= TITLE_A:
        grade = "B"
    else:
        return Grade(None, sim_guess, sim_seed, False, guess_conflict,
                     year_unproven)
    return Grade(grade, sim_guess, sim_seed, False, guess_conflict, year_unproven)


# ---------------------------------------------------------------------------
# HTTP helpers and external fetchers
# ---------------------------------------------------------------------------
def http_json(url: str, timeout: float) -> Any:
    """GET a URL and parse JSON; raises urllib errors or ValueError (bad JSON)."""
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", "replace")
    return json.loads(body)


def as_int(value: Any) -> int | None:
    """Int, or a year pulled from a textual label ('2008-2013 TV Series')."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        match = re.search(r"\b(1[89]\d{2}|20[0-3]\d)\b", value)
        return int(match.group(1)) if match else None
    return None


def fetch_imdb(cand: Candidate) -> ExternalRecord | None:
    """Look up an IMDb id on the suggestion endpoint and require an exact id hit.

    Returns None when the endpoint answers but nothing carries that exact id.
    Raises urllib errors when the CDN is unreachable.  Retries once on a
    transient timeout — measured: 2 of the first 12 lookups hit a read or
    TLS-handshake timeout, so `IMDB_TIMEOUT = 30` is paired with one retry.
    """
    query = urllib.parse.quote(cand.external_id.lower())
    url = IMDB_SUGGESTION_URL.format(q=query)
    data: Any = None
    for attempt in range(IMDB_RETRIES + 1):
        try:
            data = http_json(url, IMDB_TIMEOUT)
            break
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == IMDB_RETRIES:
                raise
            time.sleep(1.0)              # transient CDN timeout
    if not isinstance(data, dict):
        raise ValueError("imdb suggestion response is not an object")
    entries = data.get("d")
    if not isinstance(entries, list):
        return None
    hit: dict[str, Any] | None = None
    for entry in entries:
        if (isinstance(entry, dict)
                and str(entry.get("id", "")).lower() == cand.external_id.lower()):
            hit = entry
            break
    if hit is None:
        return None
    title = str(hit.get("l", "")).strip()
    if not title:
        return None
    year = as_int(hit.get("y"))
    if year is None:
        year = as_int(hit.get("tl")) or as_int(hit.get("yr"))
    poster = None
    image = hit.get("i")
    if isinstance(image, dict):
        raw = image.get("imageUrl")
        if isinstance(raw, str) and raw.startswith("http"):
            poster = raw
    imdb_id = str(hit.get("id", "")).strip() or cand.external_id
    kind = str(hit.get("qid") or hit.get("q") or "")
    return ExternalRecord(
        source="imdb",
        external_id=imdb_id,
        url=IMDB_TITLE_URL.format(imdb_id=imdb_id),
        titles={"en": title},
        year=year,
        work_type=IMDB_KIND_TO_WORK_TYPE.get(kind),
        imdb_id=imdb_id,
        poster_url=poster,
    )


def fetch_wikidata(cand: Candidate) -> ExternalRecord | None:
    """wbgetentities lookup; raises WikidataUnavailable on any network failure.

    Returns None when the API answers but the entity is missing/undecodable.
    Untested live on this host: Wikidata is unreachable here (see header).
    """
    params = urllib.parse.urlencode({
        "action": "wbgetentities", "format": "json", "ids": cand.external_id,
        "props": "labels|descriptions|claims", "languages": "en|zh|ja", "maxlag": 5,
    })
    try:
        data = http_json(f"{WIKIDATA_API_URL}?{params}", WD_TIMEOUT)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise WikidataUnavailable(
            f"wikidata unreachable: {type(exc).__name__}: {reason}") from exc
    entities = data.get("entities") if isinstance(data, dict) else None
    if not isinstance(entities, dict):
        return None
    ent = entities.get(cand.external_id)
    if not isinstance(ent, dict) or "missing" in ent or "invalid" in ent:
        return None
    titles: dict[str, str] = {}
    labels = ent.get("labels") or {}
    for lang in ("en", "zh", "ja"):
        lab = labels.get(lang)
        if isinstance(lab, dict) and isinstance(lab.get("value"), str):
            value = lab["value"].strip()
            if value:
                titles[lang] = value
    descriptions = ent.get("descriptions") or {}
    desc_en = _text_at(descriptions, "en")
    desc_zh = _text_at(descriptions, "zh")
    claims = ent.get("claims") or {}
    year = None
    time_value = _claim_value_first(claims.get("P577"))            # publication date
    if isinstance(time_value, dict):
        year = as_int(str(time_value.get("time", "")))
    elif isinstance(time_value, str):
        year = as_int(time_value)
    genres = _claim_qids(claims.get("P135")) or None               # genre
    work_type = None
    for qid in _claim_qids(claims.get("P31")):                     # instance of
        if qid in WIKIDATA_P31_TO_WORK_TYPE:
            work_type = WIKIDATA_P31_TO_WORK_TYPE[qid]
            break
    origin = _claim_qids(claims.get("P495"))                       # country of origin
    language = _claim_qids(claims.get("P407"))                    # language of work
    poster = None
    for raw in _claim_values(claims.get("P18")):                   # image
        if isinstance(raw, str) and raw.strip():
            poster = COMMONS_FILE_URL.format(name=urllib.parse.quote(raw.strip().replace(" ", "_")))
            break
    if not titles:
        return None
    return ExternalRecord(
        source="wikidata",
        external_id=cand.external_id,
        url=WIKIDATA_ENTITY_URL.format(qid=cand.external_id),
        titles=titles,
        year=year,
        work_type=work_type,
        genres=genres,
        country=origin[0] if origin else None,
        original_lang=language[0] if language else None,
        poster_url=poster,
        description_zh=desc_zh,
        description_en=desc_en,
    )


def _text_at(container: Any, key: str) -> str | None:
    if not isinstance(container, dict):
        return None
    item = container.get(key)
    if isinstance(item, dict) and isinstance(item.get("value"), str):
        value = item["value"].strip()
        return value or None
    return None


def _claim_value(claim: Any) -> Any:
    """mainsnak.datavalue.value of one statement."""
    if not isinstance(claim, dict):
        return None
    mainsnak = claim.get("mainsnak")
    if not isinstance(mainsnak, dict):
        return None
    datavalue = mainsnak.get("datavalue")
    if not isinstance(datavalue, dict):
        return None
    return datavalue.get("value")


def _claim_values(claims: Any) -> list[Any]:
    if not isinstance(claims, list):
        return []
    return [_claim_value(claim) for claim in claims]


def _claim_value_first(claims: Any) -> Any:
    values = _claim_values(claims)
    return values[0] if values else None


def _claim_qids(claims: Any) -> list[str]:
    """Q-ids of a property, in statement order."""
    out: list[str] = []
    for value in _claim_values(claims):
        if isinstance(value, dict) and isinstance(value.get("id"), str):
            out.append(value["id"])
    return out


# ---------------------------------------------------------------------------
# LLM: candidate proposal only
# ---------------------------------------------------------------------------
PROMPT_HEAD = """\
You are a candidate-ID proposer for torrent metadata enrichment.
Return ONLY one JSON object, no prose and no markdown fences:
{"candidates":[{"id_type":"imdb","id":"tt#######","confidence":0.9}],
 "title_guess":"<the work's normal title>","year_guess":1998,
 "reason":"one short sentence"}

Rules
- The example values show the shape only — never reuse the example id or year.
- IMDb ids are tt plus 6-8 digits. Wikidata ids are Q plus digits.
- Propose at most 3 ids. Propose an id only if you know from memory the exact
  work this release refers to, and its title and year agree. An empty
  candidates array is better than a guessed id.
- The file name is the ground truth for which work was distributed. If your
  memory names a different work than the file name does, return no candidate:
  never carry an id known for one work onto another work.
- Numbers inside file names are usually release metadata, not ids: codec tags,
  resolutions, group tags and hash-like strings are never ids.
- title_guess / year_guess: the work's normal title without release words, and
  its year. They are verification hints only and are never stored as metadata.
- For a single episode, propose the parent series id.
"""


def call_llm(cfg: Config, messages: list[dict[str, str]], temperature: float = 0.0,
             max_tokens: int = 350) -> str:
    """One blocking OpenAI-compatible chat call; thinking disabled, 120 s timeout."""
    body = json.dumps({
        "model": cfg.model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(
        cfg.base_url + "/chat/completions", data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + cfg.api_key},
    )
    with urllib.request.urlopen(req, timeout=LLM_TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("LLM response has no choices")
    message = choices[0].get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise ValueError("LLM response message has no usable content")
    return content


def extract_json(text: str) -> dict[str, Any]:
    """Parse the first JSON object in an LLM reply (tolerates ``` fences)."""
    text = text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) > 1:
            text = parts[1]
        if text.lower().startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in LLM output")
    obj = json.loads(text[start:end + 1])
    if not isinstance(obj, dict):
        raise ValueError("LLM output is not a JSON object")
    return obj


def safe_float(value: Any, default: float) -> float:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return max(0.0, min(1.0, float(value)))
    if isinstance(value, str):
        try:
            return max(0.0, min(1.0, float(value)))
        except ValueError:
            return default
    return default


def ask_llm(cfg: Config, seed: Seed) -> tuple[list[Candidate], LlmGuess]:
    """One LLM call -> schema-validated candidate ids plus title/year guess."""
    type_label = TYPE_LABELS.get(seed.non_adult_type, f"type_{seed.non_adult_type}")
    prompt = PROMPT_HEAD + (
        f"\nSeed file name: {seed.name[:MAX_NAME_CHARS]}\n"
        f"Cleaned release title: {clean_title(seed.name)[:160]}\n"
        f"Classifier type: {type_label}\n"
        f"File extension: {seed.extension or 'unknown'}\n"
    )
    obj = extract_json(call_llm(cfg, [{"role": "user", "content": prompt}],
                                max_tokens=cfg.max_tokens))
    candidates: list[Candidate] = []
    seen: set[tuple[str, str]] = set()
    items = obj.get("candidates")
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            id_type = str(item.get("id_type", "")).lower().strip()
            raw_id = str(item.get("id", "")).strip()
            if id_type in ("imdb", "imdb_id", "imdbid", "tt"):
                match, source = IMDB_ID_RE.match(raw_id), "imdb"
            elif id_type in ("wikidata", "wikidata_id", "wikidataid", "q"):
                match, source = WIKIDATA_ID_RE.match(raw_id), "wikidata"
            else:
                continue
            if not match:
                continue
            canonical = (match.group(1).lower() if source == "imdb"
                         else match.group(1).upper())
            key = (source, canonical)
            if key in seen:
                continue
            seen.add(key)
            candidates.append(Candidate(
                source=source, external_id=canonical,
                confidence=safe_float(item.get("confidence"), 0.5)))
    candidates.sort(key=lambda c: (-c.confidence, c.external_id))
    title_guess = obj.get("title_guess")
    guess = LlmGuess(
        title=title_guess.strip() if isinstance(title_guess, str) and title_guess.strip() else None,
        year=as_int(obj.get("year_guess")),
        reason=obj.get("reason") if isinstance(obj.get("reason"), str) else "",
    )
    return candidates[:MAX_CANDIDATES], guess


# ---------------------------------------------------------------------------
# SQL literals and statement building (dhtdb.execute, no driver)
# ---------------------------------------------------------------------------
def trunc(value: str | None, max_len: int) -> str | None:
    """Control characters out, empty -> NULL, and clamp to the column width."""
    if value is None:
        return None
    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", value).strip()
    if not cleaned:
        return None
    return cleaned[:max_len]


def sql_str(value: str | None) -> str:
    if value is None:
        return "NULL"
    escaped = (value.replace("\\", "\\\\").replace("'", "''")
                    .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))
    return f"'{escaped}'"


def sql_int(value: int | None) -> str:
    return "NULL" if value is None else str(int(value))


def sql_json(value: Any) -> str:
    return "NULL" if value is None else sql_str(json.dumps(value, ensure_ascii=False))


def work_metadata_literals(rec: ExternalRecord, run_id: str) -> tuple[str, ...]:
    """One `work_metadata` VALUES tuple; every field comes from the fetch."""
    titles = rec.titles
    return (
        sql_str(rec.source),
        sql_str(trunc(rec.external_id, COLUMN_MAX["external_id"])),
        sql_str(trunc(titles.get("en"), COLUMN_MAX["title_en"])),
        sql_str(trunc(titles.get("zh"), COLUMN_MAX["title_zh"])),
        sql_str(trunc(titles.get("ja"), COLUMN_MAX["title_ja"])),
        sql_str(trunc(titles.get("original"), COLUMN_MAX["original_title"])),
        sql_str(trunc(rec.description_zh, COLUMN_MAX["description_zh"])),
        sql_str(trunc(rec.description_en, COLUMN_MAX["description_en"])),
        sql_int(rec.year),
        sql_str(trunc(rec.work_type, COLUMN_MAX["work_type"])),
        sql_str(trunc(rec.country, COLUMN_MAX["country"])),
        sql_str(trunc(rec.original_lang, COLUMN_MAX["original_lang"])),
        sql_json(rec.genres),
        sql_str(trunc(rec.imdb_id, COLUMN_MAX["imdb_id"])),
        sql_str(trunc(rec.poster_url, COLUMN_MAX["poster_url"])),
        sql_str(trunc(rec.url, COLUMN_MAX["source_url"])),
        sql_str(trunc(run_id, COLUMN_MAX["enrich_run_id"])),
    )


def ref_literals(info_hash: str, rec: ExternalRecord, grade: str,
                method: str, run_id: str) -> tuple[str, ...]:
    """One `torrent_external_refs` VALUES tuple."""
    return (
        f"UNHEX('{info_hash}')",
        sql_str(rec.source),
        sql_str(trunc(rec.external_id, COLUMN_MAX["external_id"])),
        sql_str(trunc(rec.url, COLUMN_MAX["external_url"])),
        sql_str(grade),
        sql_str(trunc(method, COLUMN_MAX["match_method"])),
        sql_str(trunc(run_id, COLUMN_MAX["enrich_run_id"])),
    )


def upsert_statement(table: str, columns: Sequence[str], update_clause: str,
                     rows: Sequence[Sequence[str]]) -> str:
    """Multi-row INSERT ... ON DUPLICATE KEY UPDATE as one statement."""
    columns_sql = ", ".join(f"`{column}`" for column in columns)
    values_sql = ",\n".join("(" + ", ".join(row) + ")" for row in rows)
    return (f"INSERT INTO `{table}` ({columns_sql}) VALUES\n{values_sql}\n"
            f"{update_clause};")


def build_statements(
    rows: Sequence[tuple[tuple[str, ...], tuple[str, ...]]],
) -> tuple[str | None, str | None]:
    """Buffered (work_metadata, refs) rows -> at most one statement each."""
    wm = [row[0] for row in rows]
    refs = [row[1] for row in rows]
    wm_stmt = (upsert_statement("work_metadata", WORK_METADATA_COLUMNS,
                                WORK_METADATA_UPDATE, wm) if wm else None)
    ref_stmt = (upsert_statement("torrent_external_refs", REFS_COLUMNS,
                                 REFS_UPDATE, refs) if refs else None)
    return wm_stmt, ref_stmt


# ---------------------------------------------------------------------------
# Optional JSONL ledger: makes examined seeds skippable and resumes the cursor
# ---------------------------------------------------------------------------
def load_state(path: Path | None) -> tuple[set[str], str | None]:
    """Read a ledger -> (examined hashes, highest hash for the resume cursor)."""
    if path is None or not path.exists():
        return set(), None
    seen: set[str] = set()
    latest: str | None = None
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"  !! ledger line ignored: {exc}", file=sys.stderr)
                continue
            raw = obj.get("info_hash") if isinstance(obj, dict) else None
            if isinstance(raw, str) and re.fullmatch(r"[0-9a-fA-F]{40}", raw):
                upper = raw.upper()
                seen.add(upper)
                if latest is None or upper > latest:
                    latest = upper
    return seen, latest


def append_state(path: Path | None, record: dict[str, Any]) -> None:
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError as exc:
        print(f"  !! ledger write failed: {exc}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Scan / verify / write pipeline
# ---------------------------------------------------------------------------
def scan_page(source: str, types: Sequence[int], after: str | None, page: int,
              min_confidence: int) -> list[Seed]:
    """One ascending page of eligible seeds not yet linked to `source`."""
    cursor = f"AND t.info_hash > UNHEX('{after}')\n  " if after else ""
    min_conf = f"AND c.confidence >= {min_confidence}\n  " if min_confidence > 0 else ""
    sql = SCAN_SQL.format(
        source=source.replace("'", "''"), non_adult=NON_ADULT,
        types=", ".join(str(int(code)) for code in types),
        cursor=cursor, min_conf=min_conf, page=int(page))
    seeds: list[Seed] = []
    for row in dhtdb.query_rows(sql):
        if len(row) < 5:
            continue
        seeds.append(Seed(
            info_hash=row[0].upper(),
            name=row[1],
            extension=row[2] if row[2] not in ("NULL", "") else None,
            non_adult_type=int(row[3] or 0),
        ))
    return seeds


def verify_candidate(cand: Candidate, guess: LlmGuess, seed: Seed, state: RunState,
                     stats: dict[str, int]) -> Verified | None:
    """Fetch the external record and grade it; None means nothing to write."""
    rec: ExternalRecord | None = None
    try:
        if cand.source == "imdb":
            rec = fetch_imdb(cand)
            time.sleep(IMDB_SLEEP)
        else:
            rec = fetch_wikidata(cand)
    except WikidataUnavailable as exc:
        state.wikidata_dead = True                 # do not keep paying 15 s timeouts
        stats["wikidata_unavailable"] += 1
        print(f"    wikidata degraded for the rest of the run: {exc}")
        return None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        stats[f"fetch_error_{cand.source}"] += 1
        print(f"    fetch failed ({cand.source}): {type(exc).__name__}: "
              f"{getattr(exc, 'reason', exc)}")
        return None
    except (ValueError, KeyError, IndexError) as exc:          # malformed payload
        stats[f"parse_error_{cand.source}"] += 1
        print(f"    unparseable {cand.source} payload: {exc}")
        return None
    if rec is None:
        stats[f"unresolvable_{cand.source}"] += 1
        print(f"    {cand.source} {cand.external_id}: no exact external hit -> drop")
        return None
    grade = grade_candidate(rec, guess, seed)
    titles = ", ".join(f"{lang}={value}" for lang, value in rec.titles.items())
    year = "?" if rec.year is None else rec.year
    if grade.grade is None:
        stats["dropped_by_verify"] += 1
        reason = ("year_conflict" if grade.year_conflict else
                  "guess_conflict" if grade.guess_conflict else "title")
        stats[f"dropped_{reason}"] += 1
        print(f"    verify REJECT {cand.external_id} \"{titles}\" y={year} "
              f"seed={grade.sim_seed:.2f} guess={grade.sim_guess:.2f} -> drop "
              f"({reason})")
        return None
    stats[f"grade_{grade.grade}"] += 1
    if grade.year_unproven:
        stats["year_unproven"] += 1
    if grade.grade == "B":
        stats["grade_B_review_only"] += 1
    method = MATCH_METHOD_IMDB if cand.source == "imdb" else MATCH_METHOD_WIKIDATA
    print(f"    verify OK {cand.source}:{cand.external_id} \"{titles}\" y={year} "
          f"seed={grade.sim_seed:.2f} guess={grade.sim_guess:.2f} -> "
          f"grade {grade.grade}")
    return Verified(rec=rec, grade=grade.grade, sim_guess=grade.sim_guess,
                    sim_seed=grade.sim_seed, method=method)


def enrich_one(cfg: Config, seed: Seed, state: RunState, stats: dict[str, int]) -> Outcome:
    """LLM -> fetch + verify -> the best candidate that survives, at most one."""
    allowed = ("imdb", "wikidata") if cfg.source == "both" else (cfg.source,)
    try:
        candidates, guess = ask_llm(cfg, seed)
    except (ValueError, KeyError, IndexError, RuntimeError) as exc:
        stats["llm_parse_errors"] += 1
        print(f"  !! LLM reply unusable: {type(exc).__name__}: {exc}")
        return Outcome(info_hash=seed.info_hash, outcome="llm_error",
                       detail=f"{type(exc).__name__}: {exc}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        stats["llm_errors"] += 1
        reason = getattr(exc, "reason", exc)
        print(f"  !! LLM unreachable: {type(exc).__name__}: {reason}")
        return Outcome(info_hash=seed.info_hash, outcome="llm_unreachable",
                       detail=f"{type(exc).__name__}: {reason}")
    stats["llm_calls"] += 1
    usable: list[Candidate] = []
    for cand in candidates:
        if cand.source not in allowed:
            stats["candidates_off_source"] += 1
            continue
        if cand.source == "wikidata" and state.wikidata_dead:
            stats["candidates_wikidata_dead"] += 1
            continue
        usable.append(cand)
    listed = ", ".join(f"{c.source}:{c.external_id}(c={c.confidence:.2f})"
                       for c in candidates) or "none"
    print(f"  llm -> {len(candidates)} candidate(s): {listed} | guess "
          f"\"{(guess.title or '')[:40]}\" y={guess.year}")
    if not usable:
        outcome = "no_candidate" if not candidates else "candidate_source_disabled"
        stats[outcome] += 1
        return Outcome(info_hash=seed.info_hash, outcome=outcome,
                       detail="; ".join(f"{c.source}:{c.external_id}"
                                        for c in candidates))
    best: Verified | None = None
    for cand in usable:
        attempt = verify_candidate(cand, guess, seed, state, stats)
        if attempt is None:
            continue
        if best is None or (attempt.grade == "A" and best.grade != "A"):
            best = attempt
            if best.grade == "A":
                break                    # nothing beats an A: stop spending fetches
    if best is not None:
        stats["verified_ok"] += 1
        return Outcome(info_hash=seed.info_hash, outcome=f"verified_{best.grade}",
                       detail=guess.reason[:160], verified=best)
    stats["verified_none"] += 1
    return Outcome(info_hash=seed.info_hash, outcome="unverified",
                   detail="; ".join(f"{c.source}:{c.external_id}" for c in usable))


def process_seed(cfg: Config, seed: Seed, state: RunState, run_id: str,
                 stats: dict[str, int], ledger: Path | None,
                 buffer: list[tuple[tuple[str, ...], tuple[str, ...]]]) -> None:
    """Run the whole pipeline for one seed, then buffer rows / write the ledger."""
    type_label = TYPE_LABELS.get(seed.non_adult_type, f"type_{seed.non_adult_type}")
    print(f"  seed {seed.info_hash[:12]} [{type_label}] {seed.name[:70]!r}")
    outcome = enrich_one(cfg, seed, state, stats)
    stats["examined"] += 1
    if outcome.verified is not None:
        stats["seeds_verified"] += 1
        verified = outcome.verified
        buffer.append((work_metadata_literals(verified.rec, run_id),
                       ref_literals(seed.info_hash, verified.rec, verified.grade,
                                    verified.method, run_id)))
    record = outcome.as_record(run_id)
    if cfg.dry_run:
        stats["ledger_would_write"] += 1
    else:
        append_state(ledger, record)


def flush_buffer(buffer: list[tuple[tuple[str, ...], tuple[str, ...]]], cfg: Config,
                 run_id: str, stats: dict[str, int]) -> None:
    """Write the buffered rows as two upsert statements (or show them in --dry-run)."""
    if not buffer:
        return
    rows = list(buffer)
    buffer.clear()
    stats["rows_buffered_total"] += len(rows)
    wm_stmt, ref_stmt = build_statements(rows)
    if cfg.dry_run:
        print(f"[dry-run] would upsert {len(rows)} row(s) into work_metadata / "
              f"torrent_external_refs; run_id={run_id}")
        for label, stmt in (("work_metadata", wm_stmt), ("torrent_external_refs", ref_stmt)):
            if stmt is None:
                continue
            print(f"  [dry-run] {label} statement ({len(stmt)} chars):")
            print("    " + stmt.replace("\n", "\n    ")[:1400])
        return
    try:
        if wm_stmt is not None:
            dhtdb.execute(wm_stmt)
            stats["work_metadata_rows"] += len(rows)
        if ref_stmt is not None:
            dhtdb.execute(ref_stmt)
            stats["external_ref_rows"] += len(rows)
        print(f"  flushed {len(rows)} verified seed(s)")
    except RuntimeError as exc:                      # dhtdb wraps mysql failures
        stats["write_errors"] += 1
        print(f"  !! mysql write failed for a batch of {len(rows)}: {exc}",
              file=sys.stderr)


def probe_tables() -> None:
    """Fail fast on an unreachable / unreadable database before paying for LLM time."""
    for table in ("work_metadata", "torrent_external_refs", "torrent_classifications"):
        try:
            dhtdb.execute(f"SELECT 1 FROM `{table}` LIMIT 1;")
        except RuntimeError as exc:
            print(f"!! cannot read {table}: {exc}", file=sys.stderr)
            raise SystemExit(2)


def print_summary(stats: dict[str, int], elapsed: float, examined: int) -> None:
    print("\n=== external_id_enricher summary ===")
    print(f"seeds examined {examined} | llm calls {stats['llm_calls']} | "
          f"verified {stats['verified_ok']} | grade A {stats['grade_A']} "
          f"B {stats['grade_B']} | dropped by verify {stats['dropped_by_verify']} | "
          f"no candidate {stats['no_candidate']} | unverified seed {stats['verified_none']}")
    print(f"drops: title too weak {stats['dropped_title']} | LLM hint contradicts "
          f"the fetch {stats['dropped_guess_conflict']} | year contradicts "
          f"{stats['dropped_year_conflict']} | grade B without seed corroboration "
          f"(stored, needs review) {stats['grade_B_review_only']} | external year "
          f"not backed by the file name {stats['year_unproven']}")
    print(f"unresolvable ids {stats['unresolvable_imdb'] + stats['unresolvable_wikidata']} "
          f"(imdb {stats['unresolvable_imdb']} / wikidata {stats['unresolvable_wikidata']}) | "
          f"fetch errors {stats['fetch_error_imdb'] + stats['fetch_error_wikidata']} | "
          f"llm errors {stats['llm_errors']} + unusable {stats['llm_parse_errors']} | "
          f"payload parse errors {stats['parse_error_imdb'] + stats['parse_error_wikidata']} | "
          f"write errors {stats['write_errors']}")
    if stats["wikidata_unavailable"]:
        print(f"WIKIDATA DEGRADED: {stats['wikidata_unavailable']} network failure(s) -> "
              f"wikidata candidates skipped for the rest of the run")
    if examined:
        print(f"elapsed {elapsed:.1f}s ({elapsed / examined:.1f}s per examined seed)")
    print(json.dumps(stats, ensure_ascii=False, sort_keys=True))


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Propose external work ids with the LLM, fetch and verify them "
                    "from IMDb / Wikidata, then upsert work_metadata and "
                    "torrent_external_refs. The LLM never writes metadata itself.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--limit", type=int, default=100,
                    help="max seeds to examine (i.e. LLM calls) this run")
    ap.add_argument("--all", action="store_true", help="ignore --limit, run to the end")
    ap.add_argument("--batch", type=int, default=50,
                    help="seeds per scan page / per MySQL write batch")
    ap.add_argument("--source", choices=("imdb", "wikidata", "both"), default="imdb",
                    help="which external source to verify against and write")
    ap.add_argument("--types", default=",".join(str(code) for code in TARGET_TYPES),
                    help="comma separated non_adult_type codes to process")
    ap.add_argument("--min-confidence", type=int, default=0,
                    help="require torrent_classifications.confidence >= N (0 = any); "
                         "every target-type row has confidence 0 today, so N > 0 "
                         "selects nothing")
    ap.add_argument("--run-id", default=None,
                    help=f"enrich_run_id, max {COLUMN_MAX['enrich_run_id']} chars "
                         "(default: UTC timestamp)")
    ap.add_argument("--after", default=None, help="start after this info_hash (40 hex)")
    ap.add_argument("--state-file", default=None,
                    help="JSONL ledger path: examined seeds become skippable and the "
                         "cursor resumes from the last hash written")
    ap.add_argument("--dry-run", action="store_true",
                    help="fetch and verify for real, but write nothing at all")
    ap.add_argument("--base-url", default=None, help="LLM base url (or DSH_LLM_BASE_URL)")
    ap.add_argument("--model", default=None, help="LLM model (or DSH_LLM_MODEL)")
    ap.add_argument("--api-key", default=None, help="LLM api key (or DSH_LLM_API_KEY)")
    ap.add_argument("--max-tokens", type=int, default=350, help="LLM max_tokens")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    base_url = args.base_url or os.environ.get("DSH_LLM_BASE_URL") or DEFAULT_LLM_BASE_URL
    model = args.model or os.environ.get("DSH_LLM_MODEL") or DEFAULT_LLM_MODEL
    api_key = args.api_key or os.environ.get("DSH_LLM_API_KEY") or DEFAULT_LLM_API_KEY
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if len(run_id) > COLUMN_MAX["enrich_run_id"]:
        print(f"!! --run-id is longer than {COLUMN_MAX['enrich_run_id']} characters",
              file=sys.stderr)
        return 2
    types: list[int] = []
    for part in args.types.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            code = int(part)
        except ValueError:
            print(f"!! --types value {part!r} is not a number", file=sys.stderr)
            return 2
        if code not in TYPE_LABELS:
            print(f"!! unknown non_adult_type code {code}", file=sys.stderr)
            return 2
        types.append(code)
    if not types:
        types = list(TARGET_TYPES)
    cfg = Config(
        base_url=base_url.rstrip("/"), model=model, api_key=api_key,
        source=args.source, max_tokens=args.max_tokens, dry_run=args.dry_run)
    ledger = Path(args.state_file) if args.state_file else None
    seen, latest = load_state(ledger)
    after = (args.after or "").upper() or (latest if ledger else None)

    stats: dict[str, int] = {
        "examined": 0, "skipped_by_state": 0, "pages": 0, "rows_scanned": 0,
        "llm_calls": 0, "llm_errors": 0, "llm_parse_errors": 0,
        "no_candidate": 0, "candidate_source_disabled": 0,
        "candidates_off_source": 0, "candidates_wikidata_dead": 0,
        "unresolvable_imdb": 0, "unresolvable_wikidata": 0,
        "fetch_error_imdb": 0, "fetch_error_wikidata": 0,
        "parse_error_imdb": 0, "parse_error_wikidata": 0,
        "dropped_by_verify": 0, "verified_ok": 0, "verified_none": 0,
        "seeds_verified": 0, "grade_A": 0, "grade_B": 0,
        "dropped_title": 0, "dropped_guess_conflict": 0,
        "dropped_year_conflict": 0, "grade_B_review_only": 0,
        "year_unproven": 0,
        "wikidata_unavailable": 0, "write_errors": 0,
        "work_metadata_rows": 0, "external_ref_rows": 0,
        "rows_buffered_total": 0, "ledger_would_write": 0,
    }
    state = RunState(seen=seen)
    limit = 10 ** 9 if args.all else args.limit
    scan_source = "wikidata" if args.source == "wikidata" else "imdb"
    buffer: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
    print(f"run_id={run_id} source={args.source} "
          f"types={','.join(TYPE_LABELS[code] for code in types)} "
          f"limit={'all' if args.all else limit} batch={args.batch} "
          f"dry_run={args.dry_run} min_confidence={args.min_confidence} "
          f"after={after or '-'} ledger={'on' if ledger else 'off'} "
          f"llm={cfg.base_url} model={cfg.model}")
    if not args.dry_run:
        probe_tables()

    started = time.time()
    try:
        while stats["examined"] < limit:
            room = limit - stats["examined"]
            seeds = scan_page(scan_source, types, after, max(room * 3, 3),
                              args.min_confidence)
            stats["pages"] += 1
            if not seeds:
                print("scan finished: no more eligible seeds")
                break
            for seed in seeds:
                stats["rows_scanned"] += 1
                after = seed.info_hash
                if seed.info_hash in state.seen:
                    stats["skipped_by_state"] += 1
                    continue
                process_seed(cfg, seed, state, run_id, stats, ledger, buffer)
                if len(buffer) >= args.batch:
                    flush_buffer(buffer, cfg, run_id, stats)
                if stats["examined"] >= limit:
                    break
            print(f"  -- page {stats['pages']}: examined={stats['examined']} "
                  f"A={stats['grade_A']} B={stats['grade_B']} "
                  f"dropped={stats['dropped_by_verify']} "
                  f"unresolvable={stats['unresolvable_imdb'] + stats['unresolvable_wikidata']} "
                  f"elapsed={time.time() - started:.0f}s")
    except KeyboardInterrupt:
        print("\ninterrupted: flushing what is buffered", file=sys.stderr)
    finally:
        flush_buffer(buffer, cfg, run_id, stats)

    print_summary(stats, time.time() - started, stats["examined"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
