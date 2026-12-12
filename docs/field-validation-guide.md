# Sakhi Sutra field validation guide

**Status:** Preparation and secondary research only. No participant interviews or usability sessions are recorded here.

## Purpose

Check whether the SHG order workflow reflects how groups currently divide work, check quality, track earnings, and communicate with members. Use findings to make one concrete prototype or demo change. Do not present assumptions as field evidence.

## Participants to invite

Aim for 2-3 people across these roles, as available:

- SHG leader
- Federation, NGO, or livelihood-program staff member
- Buyer who places bulk orders

Do not collect participant names, phone numbers, member PINs, earnings, or other identifying details in project notes. Ask to see a notebook only if the participant offers, and keep names covered.

## Interview consent script

> We are students building a prototype to help self-help groups manage bulk orders, work progress, and payment records. I would like to ask about your experience. Taking part is voluntary; you can skip any question or stop at any time. I will take notes without your name. May I take notes? May I use an anonymous, exact quote in our presentation?

Record separate yes/no answers for note-taking and quote use. If quote use is declined, do not include a quote. If the person declines, thank them and stop.

## Interview questions

Ask about a recent real order, without requesting confidential amounts or names unless the participant volunteers information and agrees to its use.

1. How was the last bulk order divided among members, and who decided?
2. How do members find out what they earned?
3. What happens when a member or team falls behind?
4. How is quality checked, and who makes the final decision?
5. How was the order price worked out?
6. How do members who cannot read keep track of work and payments?
7. Do members work together at a centre or separately from home?
8. Is pay usually split by hours, pieces, or another method?
9. Do members have access to a basic or smart phone? Is it shared?
10. Would a phone-call service be useful? Which language would be easiest?
11. Who pays for materials up front?
12. If a batch is rejected, what happens and who bears the cost?

Use neutral follow-ups such as "Can you describe what happened?" and "What would have made that easier?" Do not suggest that the prototype already solves the problem.

## Short usability session

After an interview, ask permission to show the prototype. Give one task at a time and avoid coaching unless the participant gets stuck:

- Leader: find an item waiting for a decision and explain what they would approve or reject.
- Member: listen to the consent and verification flow, then ask for their hours or report a count.

Observe where they pause, misunderstand a term, or ask for help. Do not use a real member PIN or real earnings. Use the local demo or isolated staging data only.

## Notes template

Copy this section once per participant. Use a role label rather than a name.

```text
Participant role:
Date:
Consent to notes: yes / no
Consent to anonymous exact quote: yes / no

Observed current workflow:
What works well:
Main difficulty (participant's words or neutral paraphrase):
Phone/language/accessibility needs:
Usability task and observed friction:

Exact anonymous quote (only if explicitly permitted):
Finding supported by this session:
Design/demo change proposed:
```

## Published secondary research fallback

The team currently has no SHG leader available for an interview. These sources can support design rationale, but they are not interviews, usability findings, or validation of this specific prototype.

| Source and date | Published finding | What it can support | Limitation |
|---|---|---|---|
| [NABARD, Status of Microfinance in India 2021-22](https://www.nabard.org/auth/writereaddata/tender/2707225843somfi-2021-22-final-english.pdf#page=52), section 3.1.8 on E-Shakti | NABARD describes digitizing SHG financial and non-financial records, transactions, and reports; it says standardized digital bookkeeping supported transparency and regularity. | Shared records, the ledger, and reports address a documented record-keeping need. | E-Shakti is a bank-linkage digitization project. It does not establish how garment orders, stage work, or wages are managed by this prototype's intended users. |
| [World Bank / Japan Social Development Fund, Annual Report FY23](https://thedocs.worldbank.org/en/doc/eebd3b6577ca3a90f3b9b799c7ae0516-0060072024/original/FY23-English-JSDF-Annual-Report.pdf#page=41), India Digital Financial Inclusion of Informal Sector project (2019-2023) | The report describes smartphone ownership as a barrier in its project context and reports connectivity and digital-literacy support for women. | Keep voice interaction and leader-assisted entry as access options; do not assume every member has a smartphone or mobile data. | The statistics describe that project's context and period, not all SHG members today. It does not prove that members prefer phone calls. |
| World Bank South Asia Gender Innovation Lab, [Learning about Women's Groups: The evidence from South Asia](https://www.worldbank.org/en/news/feature/2023/03/16/learning-about-women-s-groups-the-evidence-from-south-asia), 16 March 2023 | The review emphasizes that women's groups vary in membership, purpose, and operating model, and that program documents alone do not reveal on-the-ground implementation. | Make the prototype's team and governance assumptions explicit and treat them as demo assumptions pending local feedback. | This is a regional synthesis, not evidence about the specific group or workflow modeled here. |

**Fallback conclusion:** Secondary research supports the importance of transparent group records and warns against assuming every group has the same phone access or operating model. It does not validate stage-based garment production, hourly payout splits, the proposed call menu, or the usability of this dashboard. Present these points as design rationale and limitations, not field findings. No participant quote is available.

## Separate product voice-consent wording draft

This is a team-review draft, not approved copy:

> You are speaking with Sakhi Sutra's automated assistant. Do you agree to continue so I can verify your membership and use your work information to answer your request? You may say no or stop at any time.

Before using it, the team must confirm what data the service accesses and whether the voice platform records or retains audio/transcripts. If recording is enabled, the wording must clearly say so and explain its purpose. Do not claim that audio is not recorded until the actual Lyzr/telephony settings have been checked.
