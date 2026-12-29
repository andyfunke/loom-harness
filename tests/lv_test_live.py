import unittest
import lv_live as live


class Live(unittest.TestCase):
    def test_quiet_reviewer(self):
        from unittest.mock import patch
        with patch.object(live.shutil,'which',return_value='codex'), \
             patch.dict(live.os.environ, LV_CHATGPT='live'), \
             patch.object(live.subprocess,'CREATE_NO_WINDOW',0x08000000,create=True), \
             patch.object(live.subprocess,'run',side_effect=TimeoutError) as run:
            with self.assertRaises(TimeoutError):
                live.frontier([], '.')
        args, options = run.call_args
        self.assertIn('read-only',args[0])
        self.assertTrue(options['capture_output'])
        self.assertGreater(options['timeout'],0)
        self.assertEqual(options['creationflags'],0x08000000)

    def test_receipt(self):
        ids = set()
        entry = dict(id='r1', request='request', usage={}, text='NONE', provider='gemma')
        live.check(entry, ids)
        with self.assertRaises(ValueError):
            live.check(entry, ids)
        for k in ('id','text','request'):
            with self.assertRaises(ValueError):
                live.check(dict(entry, **{k:''}), set())

    def test_no_empty_or_wrong_arm(self):
        with self.assertRaises(ValueError):
            live.audit(dict(arm='direct',calls=[]),set())
        with self.assertRaises(ValueError):
            live.audit(dict(arm='bounded',calls=[dict(id='t',text='ok',request='q',
                                                       provider='chatgpt')]),set())

    def test_confirmed_eos(self):
        entry = dict(id='x',request='q',text='',finish='stop',provider='gemma',
                     usage={'completion_tokens':1})
        live.check(entry,set())
        with self.assertRaises(ValueError):
            live.check(dict(entry,finish='length'),set())

    def test_missing_frontier(self):
        with self.assertRaises(ValueError):
            live.audit(dict(arm='hybrid',review=True,calls=[dict(id='t',text='ok',request='q',
                                                                provider='gemma')]),set())

    def test_codex(self):
        events = [dict(type='thread.started',thread_id='t'),
                  dict(type='item.completed',item=dict(type='agent_message',text='NONE',phase='final_answer')),
                  dict(type='turn.completed',usage={'output_tokens':1})]
        self.assertEqual(live.decode(events)['text'],'NONE')
        with self.assertRaises(ValueError):
            live.decode(events[:-1])
        with self.assertRaises(ValueError):
            live.decode([dict(type='item.completed',item=dict(type='command_execution'))]+events)
