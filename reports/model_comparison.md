| System | Precision | Recall | F1 |
|---|---:|---:|---:|
| Rules only | 1.000 | 0.460 | 0.630 |
| Model only | 0.889 | 0.960 | 0.923 |
| Rules + model | 1.000 | 0.440 | 0.611 |

Test sentences: 100

Rules only: 27 mistakes. First few:
  expected 1, got 0: Anjali, kindly share the access credentials with the new member.
  expected 1, got 0: Everybody must carry the ID cards to the exam hall.
  expected 1, got 0: Julia is going to follow up with the printing shop this afternoon.
  expected 1, got 0: Vishal should upload the final slides to the shared drive tonight.
  expected 1, got 0: Ritu is supposed to confirm the catering order today.

Model only: 8 mistakes. First few:
  expected 0, got 1: Did you get a chance to look at the report?
  expected 0, got 1: The new policy will apply to all the clubs from next year.
  expected 0, got 1: nobody has to stay back after the session today
  expected 1, got 0: I'm gonna ping the sponsors again on Monday morning.
  expected 0, got 1: The hospital volunteers meet every second Saturday.

Rules + model: 28 mistakes. First few:
  expected 1, got 0: Anjali, kindly share the access credentials with the new member.
  expected 1, got 0: Everybody must carry the ID cards to the exam hall.
  expected 1, got 0: Julia is going to follow up with the printing shop this afternoon.
  expected 1, got 0: Vishal should upload the final slides to the shared drive tonight.
  expected 1, got 0: Ritu is supposed to confirm the catering order today.
