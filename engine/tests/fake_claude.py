"""A fake Claude client for tests: records every request, answers from a queue. No network, no key."""
import json
from types import SimpleNamespace as NS


def message(data=None, text=None, stop='end_turn', model='claude-opus-5-5', usage=(1000, 200, 0, 0), category=None):
    body = text if text is not None else json.dumps(data)
    inp, out, cr, cw = usage
    return NS(content=[NS(type='text', text=body)], stop_reason=stop, model=model,
              stop_details=NS(category=category, explanation='') if stop == 'refusal' else None,
              usage=NS(input_tokens=inp, output_tokens=out, cache_read_input_tokens=cr, cache_creation_input_tokens=cw))


class FakeClaude:
    def __init__(self, *replies):
        self.replies, self.requests, self.batches, self.batch_requests = list(replies), [], {}, []
        self.beta = NS(messages=NS(create=self._create_beta))
        self.messages = NS(create=self._create, batches=NS(create=self._batch_create, retrieve=self._batch_retrieve, results=self._batch_results))

    def _next(self):
        r = self.replies.pop(0) if self.replies else message({'changes': [], 'questions': []})
        if isinstance(r, Exception): raise r
        return r

    def _create_beta(self, **kw):
        self.requests.append(dict(kw, _endpoint='beta')); return self._next()

    def _create(self, **kw):
        self.requests.append(dict(kw, _endpoint='messages')); return self._next()

    def _batch_create(self, requests):
        bid = f'batch_{len(self.batches) + 1}'
        self.batch_requests += requests
        self.batches[bid] = [(r['custom_id'], self._next()) for r in requests]
        self.requests.append(dict(_endpoint='batch', n=len(requests)))
        return NS(id=bid)

    def _batch_retrieve(self, bid):
        return NS(processing_status='ended')

    def _batch_results(self, bid):
        return [NS(custom_id=cid, result=NS(type='succeeded', message=m)) for cid, m in self.batches[bid]]
