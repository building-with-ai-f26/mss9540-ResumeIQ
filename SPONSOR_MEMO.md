Meher Seera<br>
Software Engineering with AI<br>
Sponsor Memo<br>
December 12, 2026

# Continue ResumeIQ with a small NYU Stern pilot

I’d keep building [ResumeIQ](https://mss9540-resumeiq.onrender.com/) as a free resource for Stern MBA students starting recruitment. I’d ask universities like NYU to pay an annual license fee so students can work through revisions between career coaching appointments. I think it’s worth continuing because even one good follow-up question can help a student uncover relevant experience they left off their resume.

## What I’d change

The hardest part of tailoring a resume is figuring out which details from your experience matter for a particular job. ResumeIQ can spot a gap, but it sometimes assumes it knows how to fill it. In my ten fictional test cases, revising the instructions for GPT-4o mini raised the score from 9/40 to 19/40. Still, none of the ten reviews gave three usable edits the student could support, which was disappointing. I think the next step would be to test a more advanced model and implement stronger guardrails to ensure that ResumeIQ only suggests improvements supported by the student’s actual experience.

Ideally, I’d start by helping a student improve one bullet at a time. In one test, the resume said, “Led 12 interviews for a checkout redesign.” I’d want ResumeIQ to ask, “What did you learn from those interviews? Did the team change anything because of it?” The student could answer, skip the question, or correct the suggested wording. If they don’t know what changed, the draft should stick to the interviews. I’d show both versions side by side and let the student decide what to keep. Lastly, I’d be willing to increase the cost per session to allow for a more detailed, interactive exchange with students. While this would increase operating costs, my goal would be to cover those expenses through annual university licensing fees while keeping the service free for students.

## What I need over the next 30 days

I’d spend 20 hours building the follow-up exchange, fixing the failure on a vague job posting and testing GPT-4.1 against GPT-4o mini on the same ten cases. I’d switch only if GPT-4.1 produces more usable edits without inventing facts. Before inviting students, I’d require all ten reviews to return a supported edit or explain why more information is needed.

**Budget.** I’d allow $20 for one month of coding tools and assume no additional hosting charge. Ten revised GPT-4o mini reviews cost $0.001716 total, about $0.00017 each. I haven’t tested GPT-4.1 yet. At OpenRouter’s rates of $2 per million input tokens and $8 per million output tokens, a review plus two follow-ups using 12,000 input and 2,000 output tokens would cost $0.024 + $0.016 = $0.04. That’s $0.80 for 20 students at one session each. I’d measure repeat use before pricing a license.

**My ask.** I don’t need an introduction yet. Once the tests pass, I’d approach a Stern MBA career coach to evaluate accuracy and recruit 20 students. If at least 15 keep a coach-verified edit, I’d meet with the director responsible for career technology purchases to discuss privacy requirements and funding for a paid pilot.
