import json
import re
import random
from typing import List, Dict, Optional, Any, Tuple

from db import find_db_answer, save_db_answer


# ===================== NORMALIZE =====================
def normalize(text: str) -> str:
    """
    Kullanıcı metnini standartlaştırır:
    - büyük harf
    - TR karakter sadeleştirme
    - noktalama temizleme
    """
    text = text.strip().upper()
    text = (text.replace("İ", "I")
                .replace("Ş", "S")
                .replace("Ğ", "G")
                .replace("Ü", "U")
                .replace("Ö", "O")
                .replace("Ç", "C"))
    # noktalama -> boşluk
    text = re.sub(r"[^A-Z0-9\s]", " ", text)
    # fazla boşlukları temizle
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_pattern(pat: str) -> str:
    """
    REGEX pattern normalize:
    - Büyük harf
    - Türkçe karakter sadeleştirme
    - ❗ Regex karakterlerini KORU
    """
    pat = pat.strip().upper()
    pat = (pat.replace("İ", "I")
               .replace("Ş", "S")
               .replace("Ğ", "G")
               .replace("Ü", "U")
               .replace("Ö", "O")
               .replace("Ç", "C"))
    return pat


# ===================== AIML RULESET =====================
class AimlRuleSet:
    def __init__(self, path: str):
        self.path = path
        self.rules: List[Dict[str, Any]] = []
        self._load()

    def _load(self):
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.rules = data.get("rules", [])

    def match(self, user_norm: str, current_context: Optional[str]) -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        Rule alanları:
          - pattern (regex)
          - response veya responses
          - set_context (opsiyonel)
          - clear_context (opsiyonel true/false)
          - when_context (opsiyonel): sadece bu context'te çalışsın
          - unless_context (opsiyonel): bu context'te çalışmasın
        """
        for r in self.rules:
            when_ctx = r.get("when_context")
            unless_ctx = r.get("unless_context")

            if when_ctx is not None and when_ctx != current_context:
                continue
            if unless_ctx is not None and unless_ctx == current_context:
                continue

            pat = normalize_pattern(r.get("pattern", ""))
            if not pat:
                continue

            try:
                ok = re.search(pat, user_norm) is not None
            except re.error:
                ok = False

            if ok:
                if "responses" in r and isinstance(r["responses"], list) and r["responses"]:
                    text = random.choice(r["responses"])
                else:
                    text = r.get("response", "")

                action = {
                    "set_context": r.get("set_context"),
                    "clear_context": bool(r.get("clear_context", False))
                }
                return (text, action)

        return None


# ===================== CELEBRITY RECOGNIZER =====================
class CelebrityRecognizer:
    """
    celebrities.json (short/long/more) destekler:
      - Ad / alias ile tanır
      - "detaylı/uzun/açıkla" gibi isteklerde long döndürür
      - "başka ne yapmış?" follow-up sorularında more döndürür
      - Ayrıca follow-up: sadece "detaylı anlat" denirse son kişi üzerinden long döndürür
    """
    def __init__(self, path: str = "celebrities.json"):
        with open(path, "r", encoding="utf-8") as f:
            self.data: List[Dict[str, Any]] = json.load(f).get("celebrities", [])
        self.last_person: Optional[Dict[str, Any]] = None

    def _wants_long(self, user_norm: str) -> bool:
        keys = ["DETAY", "DETAYLI", "UZUN", "AYRINTI", "ACIKLA", "GENIS", "DAHA FAZLA"]
        return any(k in user_norm for k in keys)

    def _is_followup_more(self, user_norm: str) -> bool:
        keys = ["BASKA NE", "DAHA NE", "NE YAPMIS", "NE YAPTI", "BASKA NELER", "BASKA NAPMIS"]
        return any(k in user_norm for k in keys)

    def _is_just_detail_request(self, user_norm: str) -> bool:
        # Sadece "DETAYLI ANLAT" gibi kısa istekler
        return self._wants_long(user_norm) and len(user_norm.split()) <= 4

    def _match_person(self, user_norm: str) -> Optional[Dict[str, Any]]:
        for c in self.data:
            name = c.get("name", "")
            if name and name in user_norm:
                return c
            for alias in c.get("aliases", []):
                if alias and alias in user_norm:
                    return c
        return None

    def handle(self, user_norm: str) -> Optional[str]:
        # 1) Follow-up: "başka ne yapmış?"
        if self._is_followup_more(user_norm):
            if not self.last_person:
                return "Kimi kastettiğini anlayamadım. Hangi ünlüden bahsediyorsun?"
            more = self.last_person.get("more", [])
            if isinstance(more, list) and more:
                return random.choice(more)
            return "Bu kişi için ek bilgi kaydım yok."

        # 2) Follow-up: sadece "detaylı anlat"
        if self._is_just_detail_request(user_norm):
            if self.last_person:
                return self.last_person.get("long") or self.last_person.get("short") or "Bu kişi hakkında bilgi bulamadım."
            return "Detaylı anlatmamı istediğin kişi kim? İsmini yazar mısın?"

        # 3) Yeni ünlü yakalama
        person = self._match_person(user_norm)
        if person:
            self.last_person = person
            if self._wants_long(user_norm):
                return person.get("long") or person.get("short") or "Bu kişi hakkında bilgi bulamadım."
            return person.get("short") or person.get("long") or "Bu kişi hakkında bilgi bulamadım."

        return None


# ===================== ANSWERING UNIT =====================
class AnsweringUnit:
    def __init__(self, aiml_files: List[str], celebrities_path: str = "celebrities.json"):
        self.rule_sets = [AimlRuleSet(p) for p in aiml_files]
        self.celebrity_recognizer = CelebrityRecognizer(celebrities_path)
        self.context: Optional[str] = None  # "FILM_MENU", "WORD_GAME", vb.

    def get_answer(self, user_text: str) -> str:
        user_norm = normalize(user_text)

        # 🎮 0) WORD GAME – dinamik 3 kelimelik hikâye
        if self.context == "WORD_GAME":
            words = [w for w in user_text.strip().split() if w]
            if len(words) < 3:
                return "Oyunu oynayabilmem için en az 3 kelime yazmalısın 🙂 (Örn: kedi masa mavi)"

            w1, w2, w3 = words[0], words[1], words[2]

            stories = [
                f"Bir gün **{w1}** sessizce ortaya çıktı. **{w2}** onu görünce şaşırdı. Derken **{w3}** her şeyi değiştirdi.\n\nBir tur daha ister misin? (evet/hayır)",
                f"**{w1}** ile başlayan sıradan bir gün, **{w2}** sayesinde maceraya dönüştü. En sonunda **{w3}** ortaya çıktı ve hikâye bambaşka oldu.\n\nTekrar oynayalım mı? (evet/hayır)",
                f"Küçük bir kasabada **{w1}**, **{w2}** ve **{w3}** arasında beklenmedik bir olay yaşandı. O günden sonra hiçbir şey eskisi gibi olmadı.\n\nBir tur daha?"
            ]

            # Bu tur bitti; kullanıcı "evet" derse rules set_context ile tekrar açılır
            self.context = None
            return random.choice(stories)

        # ⭐ 1) Ünlü tanıma (follow-up dahil)
        celeb_ans = self.celebrity_recognizer.handle(user_norm)
        if celeb_ans:
            return celeb_ans

        # 2) AIML (context destekli)
        for rs in self.rule_sets:
            m = rs.match(user_norm, self.context)
            if m:
                ans, action = m

                # context yönetimi
                if action.get("clear_context"):
                    self.context = None
                if action.get("set_context"):
                    self.context = action["set_context"]

                if ans:
                    return ans
                break

        # 3) DB
        db_ans = find_db_answer(user_norm)
        if db_ans:
            return db_ans

        # 4) fallback
        return "Buna cevap bulamadım. İstersen bana bu sorunun cevabını öğretebilirsin. (öğret: ...)"

    def teach_if_needed(self, last_user_text: str, teacher_text: str) -> bool:
        lower = teacher_text.strip().lower()
        if lower.startswith("öğret:") or lower.startswith("ogret:"):
            answer = teacher_text.split(":", 1)[1].strip()
            if answer:
                save_db_answer(normalize(last_user_text), answer)
                return True
        return False


