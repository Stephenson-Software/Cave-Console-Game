"""Characterization tests for maincode.py: every ending, saving and loading.

Each test plays the game with scripted answers and points the save path at a
temporary file, so the tracked savefile.txt is never touched.
"""

import io
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import maincode


class GameTestCase(unittest.TestCase):

	def setUp(self):
		directory = tempfile.TemporaryDirectory()
		self.addCleanup(directory.cleanup)
		self.savepath = os.path.join(directory.name, "savefile.txt")
		patcher = mock.patch.object(maincode, "save", self.savepath)
		patcher.start()
		self.addCleanup(patcher.stop)

	def play(self, *answers):
		"""Run main() with the given answers; return what it printed, including the prompts passed to input().

		Every answer must be used, so a test also fails if the game stops asking early.
		"""
		remaining = list(answers)
		def answer(prompt=""):
			print(prompt)
			return remaining.pop(0)
		output = io.StringIO()
		with mock.patch("builtins.input", side_effect=answer), redirect_stdout(output):
			with self.assertRaises(SystemExit):
				maincode.main()
		self.assertEqual(remaining, [])
		return output.getvalue()

	def printedby(self, function):
		"""Return what the given art function prints."""
		output = io.StringIO()
		with redirect_stdout(output):
			function()
		return output.getvalue()

	def writesave(self, contents):
		with open(self.savepath, "w") as savefile:
			savefile.write(contents)

	def readsave(self):
		with open(self.savepath) as savefile:
			return savefile.read()


class TestEndings(GameTestCase):

	def test_staying_outside_the_cave_ends_the_game(self):
		output = self.play("NO", "NO", "")
		self.assertIn("staring at the sun until you go blind", output)
		self.assertIn("Game over.", output)

	def test_leaving_the_chest_closed_ends_the_game(self):
		output = self.play("NO", "YES", "NO", "")
		self.assertIn("It eats you. Game over.", output)

	def test_going_down_the_hole_ends_the_game(self):
		output = self.play("NO", "YES", "YES", "DOWN", "")
		self.assertIn("You're trapped. Game over.", output)

	def test_leaving_the_cave_wins(self):
		output = self.play("NO", "YES", "YES", "LEAVE", "")
		self.assertIn("crack open a Pepsi", output)
		self.assertIn("You won!", output)
		self.assertNotIn("Game over.", output)

	def test_answers_ignore_case_and_surrounding_spaces(self):
		output = self.play(" no ", " yes ", " Yes", "leave ", "")
		self.assertIn("crack open a Pepsi", output)

	def test_every_ending_says_how_to_exit(self):
		for answers in (("NO", "NO"), ("NO", "YES", "NO"), ("NO", "YES", "YES", "DOWN"), ("NO", "YES", "YES", "LEAVE")):
			with self.subTest(answers=answers):
				output = self.play(*answers, "")
				self.assertTrue(output.rstrip().endswith("Press Enter to exit the program."), output)

	def test_reaching_an_ending_keeps_the_save_it_resumed_from(self):
		self.writesave("thirddecision")
		self.play("YES", "DOWN", "")
		self.assertEqual(self.readsave(), "thirddecision")


class TestPrompts(GameTestCase):

	def test_opening_question_lists_its_answers(self):
		output = self.play("NO", "NO", "")
		self.assertIn("Do you have a save file? YES or NO?", output)

	def test_each_decision_shows_its_art_before_listing_its_answers(self):
		for answers, art, question in (
				(("NO",), maincode.cave, "Do you want to go inside? YES or NO?"),
				(("NO", "YES"), maincode.chest, "Do you want to open it? YES or NO?"),
				(("NO", "YES", "YES"), maincode.hole, "DOWN or LEAVE?")):
			with self.subTest(question=question):
				output = self.play(*answers, "SAVE", "")
				artoutput = self.printedby(art)
				self.assertIn(artoutput, output)
				self.assertLess(output.rindex(artoutput), output.index(question))

	def test_new_game_welcomes_the_player_without_a_warning(self):
		output = self.play("NO", "NO", "")
		self.assertIn("Enjoy the game!", output)
		self.assertNotIn("can't be written", output)

	def test_every_question_is_answered_at_a_prompt(self):
		output = self.play("NO", "YES", "YES", "LEAVE", "")
		self.assertEqual(output.count("\n> \n"), 4)

	def test_every_way_into_the_game_prints_a_divider_after_the_introduction(self):
		for contents in ("", "firstdecision", "seconddecision", "thirddecision"):
			with self.subTest(contents=contents):
				self.writesave(contents)
				output = self.play("YES", "SAVE", "")
				self.assertIn("SAVE and quit.\n----------\n", output)
		with self.subTest(contents="new game"):
			output = self.play("NO", "SAVE", "")
			self.assertIn("SAVE and quit.\n----------\n", output)


class TestInvalidAnswers(GameTestCase):

	def test_invalid_answer_to_the_opening_question(self):
		output = self.play("MAYBE", "")
		self.assertIn("That wasn't an option! Press Enter to exit the program.", output)
		self.assertNotIn("You come across a cave!", output)

	def test_invalid_answer_at_each_decision(self):
		for answers in (("NO", "MAYBE"), ("NO", "YES", "MAYBE"), ("NO", "YES", "YES", "MAYBE")):
			with self.subTest(answers=answers):
				output = self.play(*answers, "")
				self.assertIn("That wasn't an option! Press Enter to exit the program.", output)

	def test_invalid_answer_keeps_an_earlier_save(self):
		self.writesave("seconddecision")
		output = self.play("YES", "MAYBE", "")
		self.assertIn("That wasn't an option!", output)
		self.assertEqual(self.readsave(), "seconddecision")

	def test_save_is_not_an_answer_to_the_opening_question(self):
		self.writesave("thirddecision")
		output = self.play("SAVE", "")
		self.assertIn("That wasn't an option! Press Enter to exit the program.", output)
		self.assertNotIn("Saving the game", output)
		self.assertEqual(self.readsave(), "thirddecision")


class TestSaving(GameTestCase):

	def test_starting_a_new_game_clears_an_existing_save(self):
		self.writesave("thirddecision")
		self.play("NO", "NO", "")
		self.assertEqual(self.readsave(), "")

	def test_starting_a_new_game_clears_an_unreadable_save(self):
		for contents in (b"fourthdecision", b"\xff\xfe\x00"):
			with self.subTest(contents=contents):
				with open(self.savepath, "wb") as savefile:
					savefile.write(contents)
				output = self.play("NO", "NO", "")
				self.assertNotIn("can't be written", output)
				with open(self.savepath, "rb") as savefile:
					self.assertEqual(savefile.read(), b"")

	def test_starting_a_new_game_keeps_a_save_that_cannot_be_written(self):
		# A directory where the save file should be can be neither opened nor cleared, as with a save file the player can't read or write.
		os.mkdir(self.savepath)
		output = self.play("NO", "NO", "")
		self.assertIn("Your save file (savefile.txt beside maincode.py) can't be written, so saving won't work this game.", output)
		self.assertIn("Enjoy the game!", output)
		self.assertTrue(os.path.isdir(self.savepath))

	def test_save_records_the_decision_the_player_stopped_at(self):
		for answers, decision in (
				(("NO", "SAVE"), "firstdecision"),
				(("NO", "YES", "SAVE"), "seconddecision"),
				(("NO", "YES", "YES", "SAVE"), "thirddecision")):
			with self.subTest(decision=decision):
				output = self.play(*answers, "")
				self.assertEqual(self.readsave(), decision)
				self.assertIn("Saving the game, see you later!", output)
				self.assertNotIn("couldn't be saved", output)
				self.assertTrue(output.rstrip().endswith("Press Enter to exit the program."), output)

	def test_saving_after_resuming_records_the_new_progress(self):
		# The last case replaces a longer saved name with a shorter one, so leftovers from the old save would show up in the new one.
		for saved, answers, decision in (
				("firstdecision", ("YES", "YES", "SAVE"), "seconddecision"),
				("firstdecision", ("YES", "YES", "YES", "SAVE"), "thirddecision"),
				("seconddecision", ("YES", "YES", "SAVE"), "thirddecision")):
			with self.subTest(saved=saved, decision=decision):
				self.writesave(saved)
				output = self.play(*answers, "")
				self.assertIn("Loading up your save!", output)
				self.assertIn("Saving the game, see you later!", output)
				self.assertEqual(self.readsave(), decision)


class TestLoading(GameTestCase):

	def test_loading_resumes_at_the_saved_decision(self):
		for decision, prompt in (
				("firstdecision", "You come across a cave!"),
				("seconddecision", "You find a treasure chest in the cave!"),
				("thirddecision", "There's a hole in the chest")):
			with self.subTest(decision=decision):
				self.writesave(decision)
				output = self.play("YES", "SAVE", "")
				self.assertIn("Loading up your save!", output)
				self.assertIn(prompt, output)
				# Saving again after a load records the same decision.
				self.assertEqual(self.readsave(), decision)

	def test_loading_skips_earlier_decisions(self):
		self.writesave("thirddecision")
		output = self.play("YES", "LEAVE", "")
		self.assertNotIn("You come across a cave!", output)
		self.assertIn("crack open a Pepsi", output)

	def test_empty_save_starts_from_the_beginning(self):
		self.writesave("")
		output = self.play("YES", "NO", "")
		self.assertIn("It doesn't look like you have a save", output)
		self.assertIn("You come across a cave!", output)

	def test_missing_save_starts_from_the_beginning(self):
		self.assertFalse(os.path.exists(self.savepath))
		output = self.play("YES", "NO", "")
		self.assertIn("It doesn't look like you have a save", output)
		self.assertIn("You come across a cave!", output)

	def test_save_of_only_whitespace_starts_from_the_beginning(self):
		self.writesave("  \n")
		output = self.play("YES", "NO", "")
		self.assertIn("It doesn't look like you have a save", output)
		self.assertIn("You come across a cave!", output)

	def test_save_surrounded_by_whitespace_still_loads(self):
		self.writesave("seconddecision\n")
		output = self.play("YES", "SAVE", "")
		self.assertIn("Loading up your save!", output)
		self.assertIn("You find a treasure chest in the cave!", output)

	def test_every_way_into_the_game_mentions_save(self):
		for contents in ("", "firstdecision", "seconddecision", "thirddecision"):
			with self.subTest(contents=contents):
				self.writesave(contents)
				output = self.play("YES", "SAVE", "")
				self.assertIn("Type SAVE at any time to SAVE and quit.", output)
		with self.subTest(contents="new game"):
			output = self.play("NO", "SAVE", "")
			self.assertIn("Type SAVE at any time to SAVE and quit.", output)

	def test_unrecognized_save_contents_end_the_program(self):
		self.writesave("fourthdecision")
		output = self.play("YES", "")
		self.assertIn("Your save file couldn't be read. Answer NO next time to start a new game. Press Enter to exit the program.", output)
		self.assertNotIn("That wasn't an option!", output)
		self.assertNotIn("Loading up your save!", output)

	def test_save_that_is_not_text_ends_the_program(self):
		with open(self.savepath, "wb") as savefile:
			savefile.write(b"\xff\xfe\x00")
		output = self.play("YES", "")
		self.assertIn("Your save file couldn't be read.", output)
		self.assertNotIn("Loading up your save!", output)

	def test_save_that_cannot_be_opened_ends_the_program(self):
		# A directory where the save file should be can't be opened for reading, as with a save file the player can't read.
		os.mkdir(self.savepath)
		output = self.play("YES", "")
		self.assertIn("Your save file couldn't be read.", output)
		self.assertNotIn("Loading up your save!", output)


class TestUnwritableSaveFile(GameTestCase):

	def setUp(self):
		super().setUp()
		# A save path inside a directory that doesn't exist can't be written, as in a read-only install.
		unwritable = os.path.join(os.path.dirname(self.savepath), "missing", "savefile.txt")
		patcher = mock.patch.object(maincode, "save", unwritable)
		patcher.start()
		self.addCleanup(patcher.stop)

	def test_new_game_still_starts(self):
		output = self.play("NO", "YES", "YES", "LEAVE", "")
		self.assertIn("Your save file (savefile.txt beside maincode.py) can't be written", output)
		self.assertIn("crack open a Pepsi", output)

	def test_save_reports_that_the_game_was_not_saved(self):
		for answers in (("NO", "SAVE"), ("NO", "YES", "SAVE"), ("NO", "YES", "YES", "SAVE")):
			with self.subTest(answers=answers):
				output = self.play(*answers, "")
				self.assertIn("Your game couldn't be saved", output)
				self.assertNotIn("see you later!", output)
				self.assertTrue(output.rstrip().endswith("Press Enter to exit the program."), output)


class TestReadOnlySaveFile(GameTestCase):

	def setUp(self):
		super().setUp()
		# The save file can be read but not written, as with a read-only file. The game's open() refuses writing, so this holds even when the tests run as root.
		def readonlyopen(path, mode="r", *args, **kwargs):
			if "w" in mode:
				raise PermissionError(13, "Permission denied", path)
			return open(path, mode, *args, **kwargs)
		patcher = mock.patch.object(maincode, "open", readonlyopen, create=True)
		patcher.start()
		self.addCleanup(patcher.stop)

	def test_resumed_game_reports_that_the_save_failed_and_keeps_the_old_save(self):
		for decision, answers in (
				("firstdecision", ("YES", "SAVE")),
				("firstdecision", ("YES", "YES", "SAVE")),
				("seconddecision", ("YES", "YES", "SAVE")),
				("thirddecision", ("YES", "SAVE"))):
			with self.subTest(decision=decision, answers=answers):
				self.writesave(decision)
				output = self.play(*answers, "")
				self.assertIn("Loading up your save!", output)
				self.assertIn("Your game couldn't be saved", output)
				self.assertNotIn("see you later!", output)
				self.assertEqual(self.readsave(), decision)

	def test_new_game_keeps_the_save_so_it_can_still_be_resumed(self):
		self.writesave("thirddecision")
		output = self.play("NO", "NO", "")
		self.assertIn("Your save file (savefile.txt beside maincode.py) can't be written, so saving won't work this game.", output)
		self.assertEqual(self.readsave(), "thirddecision")
		output = self.play("YES", "LEAVE", "")
		self.assertIn("Loading up your save!", output)
		self.assertIn("crack open a Pepsi", output)


class TestRunningAsAScript(unittest.TestCase):

	def run_copy(self, answers):
		"""Run a copy of maincode.py from an unrelated working directory.

		Returns (the copy's directory, the working directory, the completed process).
		"""
		gamedirectory = tempfile.TemporaryDirectory()
		self.addCleanup(gamedirectory.cleanup)
		workingdirectory = tempfile.TemporaryDirectory()
		self.addCleanup(workingdirectory.cleanup)
		shutil.copy(maincode.__file__, gamedirectory.name)
		process = subprocess.run(
			[sys.executable, os.path.join(gamedirectory.name, "maincode.py")],
			input=answers, cwd=workingdirectory.name,
			capture_output=True, text=True, timeout=30)
		return gamedirectory.name, workingdirectory.name, process

	def test_script_plays_through_to_an_ending(self):
		_, _, process = self.run_copy("NO\nYES\nYES\nLEAVE\n\n")
		self.assertEqual(process.returncode, 0, process.stderr)
		self.assertIn("crack open a Pepsi", process.stdout)

	def test_save_is_written_beside_maincode_not_in_the_working_directory(self):
		gamedirectory, workingdirectory, process = self.run_copy("NO\nSAVE\n\n")
		self.assertEqual(process.returncode, 0, process.stderr)
		with open(os.path.join(gamedirectory, "savefile.txt")) as savefile:
			self.assertEqual(savefile.read(), "firstdecision")
		self.assertEqual(os.listdir(workingdirectory), [])

	def test_end_of_input_at_an_ending_exits_cleanly(self):
		_, _, process = self.run_copy("NO\nNO\n")
		self.assertEqual(process.returncode, 0, process.stderr)
		self.assertEqual(process.stderr, "")
		self.assertIn("Game over.", process.stdout)

	def test_end_of_input_at_a_decision_exits_cleanly(self):
		_, _, process = self.run_copy("NO\n")
		self.assertEqual(process.returncode, 0, process.stderr)
		self.assertEqual(process.stderr, "")
		self.assertIn("You come across a cave!", process.stdout)
		# The prompt's line is finished, so the shell's prompt doesn't land on it.
		self.assertTrue(process.stdout.endswith("> \n"), process.stdout)

	@unittest.skipIf(sys.platform == "win32", "SIGINT cannot be sent to a child process on Windows")
	def test_ctrl_c_at_a_prompt_exits_cleanly(self):
		gamedirectory = tempfile.TemporaryDirectory()
		self.addCleanup(gamedirectory.cleanup)
		shutil.copy(maincode.__file__, gamedirectory.name)
		process = subprocess.Popen(
			[sys.executable, os.path.join(gamedirectory.name, "maincode.py")],
			stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
		self.addCleanup(process.kill)
		# The welcome line is flushed when the game waits for the first answer.
		self.assertIn("Welcome to Cave!", process.stdout.readline() + process.stdout.readline())
		process.send_signal(signal.SIGINT)
		_, stderr = process.communicate(timeout=30)
		self.assertEqual(process.returncode, 0, stderr)
		self.assertEqual(stderr, "")
		self.assertNotIn("savefile.txt", os.listdir(gamedirectory.name))

	def test_end_of_input_after_saving_keeps_the_save(self):
		gamedirectory, _, process = self.run_copy("NO\nYES\nSAVE\n")
		self.assertEqual(process.returncode, 0, process.stderr)
		with open(os.path.join(gamedirectory, "savefile.txt")) as savefile:
			self.assertEqual(savefile.read(), "seconddecision")

	def test_input_that_is_not_text_exits_cleanly(self):
		# Python reads ahead, so the whole pipe is decoded at the first prompt, wherever the bad byte is.
		for answers in (b"\xff\nNO\n\n", b"NO\nYES\n\xff\n\n"):
			with self.subTest(answers=answers):
				gamedirectory = tempfile.TemporaryDirectory()
				self.addCleanup(gamedirectory.cleanup)
				shutil.copy(maincode.__file__, gamedirectory.name)
				process = subprocess.run(
					[sys.executable, os.path.join(gamedirectory.name, "maincode.py")],
					input=answers, env=dict(os.environ, PYTHONIOENCODING="utf-8:strict"),
					capture_output=True, timeout=30)
				self.assertEqual(process.returncode, 0, process.stderr)
				self.assertEqual(process.stderr, b"")
				self.assertIn(b"Welcome to Cave!", process.stdout)
				# The prompt's line is finished, so the shell's prompt doesn't land on it.
				self.assertTrue(process.stdout.endswith((b"> \n", b"> \r\n")), process.stdout)
				self.assertNotIn("savefile.txt", os.listdir(gamedirectory.name))

	@unittest.skipIf(sys.platform == "win32", "a child's standard streams cannot be closed with preexec_fn on Windows")
	def test_closed_stdin_or_stdout_exits_cleanly(self):
		for descriptor in (0, 1):
			with self.subTest(closed=descriptor):
				gamedirectory = tempfile.TemporaryDirectory()
				self.addCleanup(gamedirectory.cleanup)
				shutil.copy(maincode.__file__, gamedirectory.name)
				# The same as starting the game with `<&-` or `>&-` in a shell.
				process = subprocess.run(
					[sys.executable, os.path.join(gamedirectory.name, "maincode.py")],
					preexec_fn=lambda: os.close(descriptor),
					stdout=subprocess.DEVNULL if descriptor == 1 else subprocess.PIPE,
					stderr=subprocess.PIPE, text=True, timeout=30)
				self.assertEqual(process.returncode, 0, process.stderr)
				self.assertEqual(process.stderr, "")
				self.assertNotIn("savefile.txt", os.listdir(gamedirectory.name))


class MilestoneTest(GameTestCase):

	def milestones(self, *answers):
		with mock.patch.object(maincode, "reached") as reached:
			self.play(*answers)
		return [call.args[0] for call in reached.call_args_list]

	def test_eachStepIsAnnouncedWhenItIsTaken(self):
		self.assertEqual(self.milestones("NO", "NO", ""), [])
		self.assertEqual(self.milestones("NO", "YES", "NO", ""), ["entered-cave"])
		self.assertEqual(self.milestones("NO", "YES", "YES", "DOWN", ""), ["entered-cave", "opened-chest"])
		self.assertEqual(self.milestones("NO", "YES", "YES", "LEAVE", ""), ["entered-cave", "opened-chest", "escaped"])

	def test_loadingASaveAnnouncesNothingEarnedBefore(self):
		self.writesave("thirddecision")
		self.assertEqual(self.milestones("YES", "DOWN", ""), [])

	def test_reachedTellsThePageAndNeverRaises(self):
		js = mock.Mock()
		with mock.patch.dict(sys.modules, {"js": js}):
			maincode.reached("escaped")
			js.takArcade.assert_called_once_with('{"kind": "reached", "milestone": "escaped"}')
			js.takArcade.side_effect = RuntimeError("no page")
			maincode.reached("escaped")
		maincode.reached("escaped")


if __name__ == "__main__":
	unittest.main()
