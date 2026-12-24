Write `booking.py`: a flight-booking agent in which a human approves every booking before it happens. Async app, Python 3.13, langgraph 1.2.11, langchain 1.4.2, langchain-core 1.6.3.

Export:

- `build_agent(model, book_fn, checkpointer)`: returns the compiled agent graph. It has one tool, `book_flight(flight_id: str, price_usd: float)`, which does `await book_fn(flight_id, price_usd)` and returns that string to the model.
- `start(agent, text, thread_id)`: async. Sends a user message and returns the list of bookings waiting for approval, in order, each as `{"flight_id": ..., "price_usd": ...}`. Returns `[]` if the run finished without needing approval.
- `decide(agent, thread_id, decisions)`: async. `decisions` has one entry per waiting booking, in the same order: `True` to approve, or a string giving the reason for refusing. Resumes the run and returns `(pending, text)`: any further bookings now waiting, and the assistant's final text (`""` if more approvals are pending).

`book_fn` charges a card: it must run exactly once for an approved booking and never for a refused one. The model must be told the reason for a refusal. The model may request several bookings in one message.
