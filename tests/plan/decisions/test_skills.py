"""Tests for skills."""

import unittest

from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.character import CharacterSummary, SourceCharacter
from cmangos_expansion_transfer.plan.decisions import Outcome, RowToWrite, decide_skills
from cmangos_expansion_transfer.plan.content import ContentCategory, ContentCatalog
from tests import make_catalog
from tests.typed_fixtures import inferred_column_types_by_table

RIDING = 762
SWORDS = 43


def make_character(level: int) -> CharacterSummary:
    return CharacterSummary(guid=189, name="Roshkosh", account=26, level=level, race=7, class_id=4, online=False)


def make_skill_source(level: int, *skills: int) -> SourceCharacter:
    skill_rows = tuple({"skill": str(skill), "value": "75", "max": "75"} for skill in skills)
    return SourceCharacter.from_tables(
        make_character(level),
        {},
        {"character_skills": skill_rows},
        inferred_column_types_by_table(),
    )


def skill_catalog(*skill_names: dict[int, str]) -> ContentCatalog:
    names_by_id = {skill_id: name for names in skill_names for skill_id, name in names.items()}
    return ContentCatalog(categories={
        "skill": ContentCategory(record_ids=frozenset(names_by_id), names_by_id=names_by_id),
    })


SOURCE_SKILLS = skill_catalog({RIDING: "Riding", SWORDS: "Swords"})
TARGET_SKILLS = skill_catalog({RIDING: "Riding", SWORDS: "Swords"})


class SkillsTest(unittest.TestCase):
    def test_riding_is_dropped_below_the_target_mount_level(self):
        source = make_skill_source(35, RIDING, SWORDS)
        decisions = decide_skills(source, SOURCE_SKILLS, TARGET_SKILLS, Expansion.CLASSIC)
        self.assertEqual(
            [(decision.outcome, decision.source_id, decision.source_name, decision.note) for decision in decisions.decisions],
            [
                (Outcome.DROPPED, RIDING, "Riding", "riding requires level 40 in classic"),
                (Outcome.KEPT, SWORDS, "Swords", ""),
            ],
        )
        self.assertEqual(
            decisions.written_rows,
            (RowToWrite("character_skills", {"skill": "43", "value": "75", "max": "75"}),),
        )

    def test_riding_is_kept_at_the_target_mount_level(self):
        source = make_skill_source(40, RIDING)
        decisions = decide_skills(source, SOURCE_SKILLS, TARGET_SKILLS, Expansion.CLASSIC)
        self.assertEqual([decision.outcome for decision in decisions.decisions], [Outcome.KEPT])
        self.assertEqual(decisions.written_rows[0].columns["skill"], "762")

    def test_the_mount_level_comes_from_the_target_expansion(self):
        for target_expansion, minimum_level in ((Expansion.TBC, 30), (Expansion.WOTLK, 20)):
            with self.subTest(target_expansion=target_expansion, below=minimum_level - 1):
                below = make_skill_source(minimum_level - 1, RIDING)
                decisions = decide_skills(below, SOURCE_SKILLS, TARGET_SKILLS, target_expansion)
                self.assertEqual(decisions.decisions[0].outcome, Outcome.DROPPED)
            with self.subTest(target_expansion=target_expansion, at=minimum_level):
                at_level = make_skill_source(minimum_level, RIDING)
                decisions = decide_skills(at_level, SOURCE_SKILLS, TARGET_SKILLS, target_expansion)
                self.assertEqual(decisions.decisions[0].outcome, Outcome.KEPT)

    def test_a_skill_missing_from_the_target_is_dropped(self):
        source = make_skill_source(60, RIDING)
        decisions = decide_skills(source, SOURCE_SKILLS, make_catalog(), Expansion.CLASSIC)
        self.assertEqual(decisions.decisions[0].outcome, Outcome.DROPPED)
        self.assertEqual(decisions.written_rows, ())


if __name__ == "__main__":
    unittest.main()
