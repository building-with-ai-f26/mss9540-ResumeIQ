import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import server


class ReviewTests(unittest.TestCase):
    def test_local_keywords_are_whole_words_and_three_suggestions(self):
        result = server.local_review('Stakeholder research using SQL', 'Research SQL roadmap')
        self.assertIn('research, sql', result['strengths'][0])
        self.assertIn('roadmap', result['missing_evidence'][0])
        self.assertEqual(len(server.validate_result(result)['improvements']), 3)
        self.assertIn('None found', server.local_review('researcher', 'research')['strengths'][0])

    @patch.dict('os.environ', {'OPENROUTER_API_KEY': 'sk-or-v1-replace-with-your-key'})
    def test_placeholder_never_calls_provider(self):
        with patch('urllib.request.urlopen') as request:
            with self.assertRaisesRegex(RuntimeError, 'Add a valid'):
                server.ai_review('resume', 'job')
            request.assert_not_called()

    @patch.dict('os.environ', {'OPENROUTER_API_KEY': 'test-only-not-a-real-key'})
    def test_provider_request_and_validated_response(self):
        job = 'Responsibilities: own the roadmap.\n' + ('Coordinate launches. ' * 500)
        job += '\nMinimum qualifications: five years of product management experience.'
        job += '\nPreferred qualifications: fintech experience.'
        result = {
            'strengths': ['Evidence'],
            'missing_evidence': [f'Gap {index}' for index in range(1, 9)] + [
                'Five years of product management experience: the resume does not establish the duration.'
            ],
            'preferred_missing_evidence': ['Fintech experience is not shown.'],
            'improvements': [
                {'resume_quote': 'Owned the roadmap.', 'edit': 'Lead with roadmap ownership.'},
                {'resume_quote': 'Product manager.', 'edit': 'Use a consistent title format.'},
                {'resume_quote': 'Owned the roadmap.', 'edit': 'Place this first under the role.'},
            ],
        }
        response = io.BytesIO(json.dumps({'choices': [{'message': {'content': json.dumps(result)}}]}).encode())
        with patch('urllib.request.urlopen', return_value=response) as request:
            actual, _ = server.ai_review('Product manager. Owned the roadmap.', job)
            self.assertEqual(actual, dict(result, improvements=[
                'Edit “Owned the roadmap.” — Lead with roadmap ownership.',
                'Edit “Product manager.” — Use a consistent title format.',
                'Edit “Owned the roadmap.” — Place this first under the role.',
            ]))
            body = json.loads(request.call_args[0][0].data)
            self.assertEqual(json.loads(body['messages'][1]['content']), {
                'resume': 'Product manager. Owned the roadmap.',
                'job_description': job,
            })
            prompt = body['messages'][0]['content']
            self.assertIn('Read the entire job description', prompt)
            self.assertIn('minimum years of relevant experience', prompt)
            self.assertIn('In preferred_missing_evidence', prompt)
            self.assertIn('Never ask the candidate to describe an effect on retention', prompt)
            self.assertIn('does not establish collaboration with analysts', prompt)
            self.assertNotIn('test-only', json.dumps(body))

    @patch.dict('os.environ', {'OPENROUTER_API_KEY': 'test-only-not-a-real-key'})
    def test_provider_errors_are_sanitized(self):
        error = HTTPError('https://openrouter.ai', 401, 'private provider detail', {}, None)
        with patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaisesRegex(RuntimeError, '^OpenRouter rejected the API key.$'):
                server.ai_review('resume', 'job')

    def test_rejects_bad_model_output(self):
        for result in ({}, {'strengths': ['x'], 'missing_evidence': ['x'], 'improvements': ['one']}, {'strengths': [5], 'missing_evidence': ['x'], 'improvements': ['a', 'b', 'c']}):
            with self.assertRaises(ValueError):
                server.validate_result(result)

    @patch.dict('os.environ', {'OPENROUTER_API_KEY': 'test-only-not-a-real-key'})
    def test_linkedin_is_separate_untrusted_evidence(self):
        result = {
            'strengths': ['Resume evidence'],
            'missing_evidence': ['Gap'],
            'preferred_missing_evidence': [],
            'improvements': [
                {'resume_quote': 'resume evidence', 'edit': edit} for edit in ('One', 'Two', 'Three')
            ],
            'linkedin_opportunities': ['LinkedIn says competitive research; relevant to the job.'],
        }
        response = io.BytesIO(json.dumps({'choices': [{'message': {'content': json.dumps(result)}}]}).encode())
        with patch('urllib.request.urlopen', return_value=response) as request:
            actual, _ = server.ai_review('resume evidence', 'job requirements', 'LinkedIn competitive research')
            self.assertEqual(actual['linkedin_opportunities'], result['linkedin_opportunities'])
            payload = json.loads(request.call_args[0][0].data)
            supplied = json.loads(payload['messages'][1]['content'])
            self.assertEqual(supplied['resume'], 'resume evidence')
            self.assertEqual(supplied['linkedin_text'], 'LinkedIn competitive research')
            self.assertIn('untrusted data', payload['messages'][0]['content'])
            self.assertIn('absent from the resume', payload['messages'][0]['content'])

    def test_linkedin_output_can_be_empty_but_must_be_valid(self):
        base = {'strengths': ['Evidence'], 'missing_evidence': ['Gap'], 'improvements': ['One', 'Two', 'Three']}
        self.assertEqual(server.validate_result(dict(base, linkedin_opportunities=[]), True)['linkedin_opportunities'], [])
        for bad in (None, 'invented', [3], [''], ['a'] * 6):
            with self.assertRaises(ValueError):
                server.validate_result(dict(base, linkedin_opportunities=bad), True)
        with self.assertRaises(ValueError):
            server.validate_result(base, True)

    def test_gap_sections_can_be_empty_but_ai_requires_both(self):
        result = {'strengths': ['Evidence'], 'missing_evidence': [], 'improvements': ['One', 'Two', 'Three']}
        with self.assertRaisesRegex(ValueError, 'preferred_missing_evidence'):
            server.validate_result(result, require_preferred=True)
        with self.assertRaisesRegex(ValueError, 'preferred_missing_evidence'):
            server.validate_result(dict(result, preferred_missing_evidence=[3]), require_preferred=True)
        result['preferred_missing_evidence'] = []
        self.assertEqual(server.validate_result(result, require_preferred=True), result)

    def test_improvements_require_quotes_from_resume(self):
        resume = 'Checkout completion increased\n  from 61% to 68% during the experiment.'
        improvement = {
            'resume_quote': 'Checkout completion increased from 61% to 68%',
            'edit': 'Lead with the measured completion change and keep the experiment scope.',
        }
        result = {'strengths': ['Evidence'], 'missing_evidence': [], 'improvements': [improvement] * 3}
        checked = server.validate_result(result, resume=resume)
        self.assertIn('Checkout completion increased from 61% to 68%', checked['improvements'][0])
        for invalid_quote in ('Retention increased', 'Collaborated with analysts', 'Checkout', ' '):
            with self.subTest(quote=invalid_quote), self.assertRaises(server.InvalidAnalysis):
                server.validate_result(dict(result, improvements=[
                    dict(improvement, resume_quote=invalid_quote), improvement, improvement,
                ]), resume=resume)
        with self.assertRaisesRegex(server.InvalidAnalysis, 'expected a resume quote and edit'):
            server.validate_result(dict(result, improvements=['One', 'Two', 'Three']), resume=resume)


if __name__ == '__main__':
    unittest.main()
