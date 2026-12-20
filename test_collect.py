import unittest
from unittest.mock import patch
import collect
class Tests(unittest.TestCase):
    def test_ticket(self):
        with patch.dict('os.environ',{'TICKETMASTER_API_KEY':'fake'}), patch.object(collect,'get',return_value={'_embedded':{'events':[{'id':'1','name':'Band','_embedded':{'attractions':[{'name':'Band'}]}}]},'page':{'totalPages':1}}):
            self.assertEqual(collect.ticketmaster()[0]['artist'],'Band')
    def test_trivia(self):
        with patch.object(collect,'get',return_value={'response_code':0,'results':[{'question':'A &amp; B','correct_answer':'C','incorrect_answers':['D','E','F'],'category':'test','difficulty':'easy'}]}):
            self.assertEqual(collect.trivia()[0]['title'],'A & B')
    def test_rss(self):
        with patch.object(collect,'fetch',return_value=b'<rss><channel><item><title>Tour</title><link>https://example.org/tour</link></item></channel></rss>'):
            self.assertEqual(collect.rss('','Test')[0]['title'],'Tour')
if __name__=='__main__': unittest.main()
