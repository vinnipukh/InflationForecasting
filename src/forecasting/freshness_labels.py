"""
freshness_labels.py — label every scraped food product (COICOP 01) as fresh or shelf-stable.

A product is labelled from its TÜİK code (7-digit item code when the store gave one, else the
5-digit subclass from the store code or the name classifier) and then corrected by its name,
because store codes are assigned by keyword and are noisy ("çilekli süt" lands in strawberries,
"dondurulmuş karides" in beef).

Classes
-------
fresh_strict   unprocessed perishables: fresh/chilled meat, poultry, offal, fresh fish, eggs,
               fresh fruit, fresh vegetables and potatoes (≈ the "unprocessed food" of central
               bank core measures)
fresh          fresh_strict + short-life perishables that are lightly processed: bread, simit,
               poğaça, baklava, pasteurised (daily) milk, yoghurt, ayran, kaymak, fresh herbs
shelf          everything else in division 01 that can be stored for months at room temperature
               or frozen: cereals, pasta, flour, biscuits, packaged cakes, UHT milk, cheese,
               butter, oils, cured and frozen meat/fish, canned/frozen/dried fruit and vegetables,
               pulses, olives, sugar, confectionery, sauces, spices, ready meals, beverages
None           product cannot be placed in a food subclass, or is clearly not food (pet food,
               cloths, seeds for planting…) → left out of both indices

`fresh_strict` is a subset of `fresh`; the shelf class is the same in both splits.
"""
from __future__ import annotations

import re

import pandas as pd

# 5-digit subclasses whose products are unprocessed perishables
STRICT_SUB = {"01122", "01124", "01131", "01148",
              "01161", "01162", "01163", "01164", "01165",
              "01171", "01172", "01173", "01174", "01175"}
STRICT_EXCEPT7 = {"0117476"}                      # table olives sit in 01174 but keep for months
# 7-digit items that are short-life perishables (broad fresh only)
BROAD7 = {"0111311", "0111398", "0111399",        # bread, baklava, simit/poğaça
          "0114601", "0114605",                   # yoghurt, ayran
          "0119401"}                              # fresh herbs
BROAD_SUB = {"01146"}                             # yoghurt & ayran, whole subclass

# name patterns (names are normalised: lower-case ASCII, see turkey_inflation._norm)
PROCESSED = re.compile(
    r"dondurul|donuk|\bdnk\b|frozen|freeze|kurutul|\bdried\b|konserve|salca|dogranmis|"
    r"soyulmus|tursu|\bpure|recel|marmelat|\bcips|chips|corba|aroma|cesni|\bsosu\b|kroket|"
    r"nugget|snitzel|sinitzel|schnitzel|\bpane\b|kaplama|kavurma|fume|tutsu|sucuk|salam|sosis|"
    r"jambon|pastirma|noodle|konsantre|\bozu\b|\bsuyu\b|nektar|kurusu|pekmez|\bjel\b|milkshake|"
    r"gofret|biskuvi|\bkek\b|cikolata|dolgulu|\bhazir\b|yemegi|marine|glaze|\btoz\b|baharat|"
    r"\bsalata sos|ketcap|mayonez|\bkuru\b(?! yolum)|atistirma|cubuk|\bbar\b|\btablet\b|"
    r"dondurma|pulbiber|\bpul\b|isot|\bun\b|\bunu\b|kraker|galeta|grissini|peksimet|tortilla|"
    r"icecek|limonata|\bseker|sekerleme|sakiz|kurabiye|pismis|doner|borek|salatasi|ezmesi|"
    r"tereyag|labne|peynir|\bpuding|parmak patates|citir|superfresh|dr\.? ?oetker|pakmaya|"
    r"\beti\b|ulker|solen|nestle|algida|bagdat|gerber|hero baby|\bmeze|dolma\b|kizartma|"
    r"\bwrap\b|sandvic|pizza|lokum|helva|\bkuruyemis|\bcam\b|kavanoz|\bcc\b|\bcayi?\b|oreo|"
    r"cordon bleu|churros|kesim patates|kunefe|sufle")
# packaged brands / words that never denote raw produce, meat or eggs (strict class only:
# Danone or Activia yoghurt stays fresh)
NOT_RAW = re.compile(r"danone|activia|dovido|\bhero\b|danette|oneo|probiyotik|bebek|surpriz|kinder|"
                     r"toybox|chupa|tofita|\bkent\b|\btat\b|penguen|teneke|kavaniz|tapenade|"
                     r"rendelen|onigiri|sushi")
FLAVOURED = re.compile(
    r"(?:cilek|muz|elma|portakal|limon|visne|kiraz|seftali|kayisi|uzum|karpuz|kavun|\bnar|mango|"
    r"ananas|meyve|domates|biber|sogan|sarimsak|mantar|ispanak|havuc|patates|misir|tavuk|dana|"
    r"kuzu|\bet|balik|\bton|frambuaz|bogurtlen|mersin|armut|ayva|incir|kivi|mandalina|greyfurt|"
    r"nane|maydanoz|dereotu|kabak|patlican|bezelye|fasulye|brokoli|lahana|pirasa|kereviz|turp|"
    r"salatalik|hindistan cevizi|findik|fistik|kakao|vanilya|karamel)(?:li|lu)\b")
LIQUID = re.compile(r"\d\s?(?:ml|lt|cl|l)\b|\blitre")                # no fresh produce sold by volume
SMALL_PACK = re.compile(r"(?<![\d.,])(?:[1-9]\d?)\s?(?:g|gr|gram)\b")  # < 100 g: candy, dried, snacks
NOT_FOOD = re.compile(
    r"\bkedi|kopek|\bmama\b|pouch|whiskas|\bbez\b|mikrofiber|\bsac\b|gunes|dudak|sampuan|"
    r"oyuncak|\bkabi\b|aluminyum|tohum|\bfide|saksi|kalem|deterjan|kozmetik|\bkrem\b|losyon|"
    r"\bpets?\b|\bsabun|bluetooth|kolonya|torba|aseton|klavye|hoparlor|kulaklik|figur|aleti|"
    r"deodorant|camasir|bulasik|\bfinish\b|domestos|parlatici|kayganlastirici|oksidan|\bregl|"
    r"\bped\b|kristal|\bmum\b|kokusu|kokulu|sprey|mendil|pecete|kirpik|oje|parfum|kulak|makas|"
    r"koleston|havlu|oyun|kablo|\btup\b|palette|boya|pil\b|\bsarj|piranha|aydinlatma|\bisik\b|"
    r"bicag|pelus|creme supreme|\bbref\b|metaltex")
DAIRY_FRESH = re.compile(r"\b(?:yogurt|yogurdu|ayran|kefir)\b")
BREAD = re.compile(r"ekmek|\bsimit|pogaca|baklava|\bpide\b|bazlama|\bacma\b|\bbaget\b|\blavas")
DAILY_MILK = re.compile(r"pastorize|gunluk|\bcig\b")
KAYMAK = re.compile(r"kaymak")
HERBS = re.compile(r"maydanoz|maydonoz|dereotu|\broka\b|\btere\b|feslegen|\bdemet\b|taze nane")
PRODUCE_SUBS = {s for s in STRICT_SUB if s.startswith(("0116", "0117"))}


def item_codes(raw: pd.Series, food_subs: set[str]) -> tuple[pd.Series, pd.Series]:
    """(7-digit code or '', 5-digit food subclass or '') from the store's raw code column."""
    c = raw.fillna("").astype(str).str.replace(r"\D", "", regex=True)
    lost = ~c.str.startswith("01") & ("0" + c).str.startswith("01")
    c = c.where(~lost, "0" + c)
    c7 = c.where(c.str.startswith("01") & (c.str.len() >= 7), "").str[:7]
    s5 = c.str[:5].where(c.str[:5].isin(food_subs), "")
    return c7, s5


def label(keys: pd.Series, raw_codes: pd.Series, smap: dict, food_subs: set[str]) -> pd.DataFrame:
    """Per product: sub (5-digit subclass used for weighting), cls (fresh | shelf | None) and
    strict (True for fresh_strict products)."""
    keys = keys.reset_index(drop=True)
    c7, s5 = item_codes(raw_codes.reset_index(drop=True), food_subs)
    s5 = s5.where(s5 != "", keys.map(smap).fillna("").astype(str))
    s5 = s5.where(s5.isin(food_subs), "")
    c7 = c7.where(c7.str[:5] == s5, "")            # item code must agree with the subclass used

    hard = keys.str.contains(PROCESSED)
    processed = hard | keys.str.contains(FLAVOURED) | keys.str.contains(LIQUID) \
        | (s5.isin(PRODUCE_SUBS) & keys.str.contains(SMALL_PACK))
    # yoghurt, ayran and kefir are often filed under milk or even fruit by store codes
    dairy = keys.str.contains(DAIRY_FRESH) & ~hard
    s5 = s5.where(~dairy, "01146")
    c7 = c7.where(~dairy, "")
    strict = s5.isin(STRICT_SUB) & ~c7.isin(STRICT_EXCEPT7) \
        & ~(s5.eq("01174") & keys.str.contains(r"zeytin")) & ~processed \
        & ~keys.str.contains(NOT_RAW)
    not_bread = keys.str.contains(r"tavuk|margarin")
    broad = (
        (c7.isin(BROAD7) & ~(s5.eq("01113") & not_bread)) | s5.isin(BROAD_SUB)
        | (s5.eq("01113") & (c7.eq("") | c7.isin({"0111392"})) & keys.str.contains(BREAD)
           & ~not_bread)
        | (s5.isin({"01141", "01142"}) & keys.str.contains(DAILY_MILK))
        | (s5.eq("01143") & keys.str.contains(KAYMAK))
        | (s5.eq("01194") & c7.eq("") & keys.str.contains(HERBS))
    ) & ~hard       # "çilekli yoğurt" is still a chilled perishable; flavour words only bind produce
    # a code-based fresh label is only kept when the name is not processed: "kurutulmuş domates",
    # "çilekli süt", "kuru nane", "tortilla" become shelf-stable
    fresh = strict | broad
    cls = pd.Series("shelf", index=keys.index, dtype=object).where(~fresh, "fresh")
    cls = cls.where((s5 != "") & ~keys.str.contains(NOT_FOOD), None)
    return pd.DataFrame({"key": keys, "sub": s5, "code7": c7, "cls": cls,
                         "strict": strict & cls.eq("fresh")})
