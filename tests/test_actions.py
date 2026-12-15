import unittest

from studio.actions import classify_action, extract_actor_action


class ActorActionTests(unittest.TestCase):
    def setUp(self):
        self.names = ["Raka", "Sari", "Mimi", "Kiko", "Induk"]

    def test_actor_clause_stops_before_next_character(self):
        action = "Raka menyingkap daun dengan hati-hati. Sari berjongkok. Mimi mendekati Kiko, anak kucing kecil yang mengintip dari balik pot, lalu Kiko keluar perlahan."
        self.assertEqual(extract_actor_action(action, "Raka", self.names), "Raka menyingkap daun dengan hati-hati.")
        self.assertEqual(extract_actor_action(action, "Sari", self.names), "Sari berjongkok.")
        self.assertEqual(extract_actor_action(action, "Mimi", self.names), "Mimi mendekati Kiko, anak kucing kecil yang mengintip dari balik pot, lalu")
        self.assertEqual(
            extract_actor_action(action, "Kiko", self.names),
            "Kiko, anak kucing kecil yang mengintip dari balik pot, lalu Kiko keluar perlahan.",
        )

    def test_actor_object_mention_does_not_hide_later_subject_action(self):
        action = "Kiko berlari kecil keluar dari balik semak dan menghampiri Induk. Induk merendahkan kepala untuk menyentuh dahi Kiko. Mimi duduk dengan tenang di samping mereka."
        induk_action = extract_actor_action(action, "Induk", self.names)
        self.assertIn("merendahkan kepala", induk_action)
        self.assertIn("menyentuh dahi Kiko", induk_action)
        self.assertNotIn("Mimi duduk", induk_action)
        self.assertFalse(classify_action(induk_action)["walk"])
        self.assertTrue(classify_action(induk_action)["lower_head"])
        kiko_action = extract_actor_action(action, "Kiko", self.names)
        self.assertIn("berlari kecil", kiko_action)
        self.assertNotIn("Induk merendahkan", kiko_action)
        self.assertFalse(classify_action(kiko_action)["lower_head"])

    def test_group_action_is_shared_when_actor_is_not_named(self):
        action = "Ketiganya berhenti saat mendengar suara dari kebun; Mimi mengangkat telinga dan menoleh."
        self.assertEqual(extract_actor_action(action, "Raka", self.names), action)

    def test_missing_actor_does_not_inherit_another_actors_action(self):
        self.assertEqual(extract_actor_action("Mimi berjalan ke pagar.", "Sari", self.names), "")

    def test_cues_distinguish_ear_raise_from_arm_reach(self):
        cues = classify_action("Mimi mengangkat telinga dan menoleh ke pagar.")
        self.assertFalse(cues["reach"])
        self.assertTrue(cues["turn"])
        self.assertTrue(cues["ear_raise"])

    def test_cues_cover_walk_crouch_wave_and_emotion(self):
        cues = classify_action("Sari berjalan, berjongkok, lalu tersenyum dan melambai.")
        self.assertTrue(cues["walk"])
        self.assertTrue(cues["crouch"])
        self.assertTrue(cues["happy"])
        self.assertTrue(cues["wave"])

    def test_kiko_reunion_cue_detects_run(self):
        cues = classify_action("Kiko berlari kecil keluar dari balik semak dan menghampiri Induk.")
        self.assertTrue(cues["walk"])


if __name__ == "__main__":
    unittest.main()
