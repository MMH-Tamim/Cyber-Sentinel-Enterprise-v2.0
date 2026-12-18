"""Generate synthetic multi-post sequences for Cyber Sentinel Enterprise v2.0.

Each CSV row is a sequence (multiple drafts separated by a blank line), not a
single standalone post. The corpus is generated from held-out template families
so the optional lexical baseline cannot obtain an artificially easy random-row
split where near-identical templates occur in both partitions.
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

FIELDNAMES = [
    "sequence_id", "text", "labels", "group_id", "template_id", "post_count",
    "source_type", "consent_basis",
]
LABELS: tuple[str, ...] = ()  # Populated from POSITIVE_FAMILIES after its declaration.

# Ordinary sequences deliberately include harmless plans, hobbies, entertainment,
# generic work-related language and fictional/third-party references.
NORMAL_FAMILIES = (
    ("A little time spent {hobby_a}.", "Yesterday I also enjoyed {hobby_b}.", "The new {creative_item} turned out nicely.", "A relaxing way to end the day."),
    ("I started {creative_item} this week.", "The latest chapter was surprisingly good.", "I might try {hobby_a} next.", "Keeping things simple this weekend."),
    ("A friend recommended {book_or_show}.", "The story has an interesting character.", "I enjoyed the soundtrack too.", "Looking forward to the next episode."),
    ("Trying a new recipe today.", "The first attempt was better than expected.", "I may change the seasoning next time.", "Cooking can be a fun experiment."),
    ("Spent some time learning {hobby_a}.", "The first few attempts were messy.", "Practice made a little difference.", "It is nice to learn something new."),
    ("The weather was perfect for reading.", "I finally finished {book_or_show}.", "The ending was unexpected.", "A good story stays with you."),
    ("I watched a documentary about {topic}.", "The presenter explained it well.", "I saved a few ideas to explore later.", "Always something new to learn."),
    ("A quiet afternoon with {hobby_b}.", "I tried a different approach.", "The result made me smile.", "No plans needed for a good day."),
    ("The new album has been on repeat.", "One song stood out immediately.", "The artwork is lovely too.", "Music makes ordinary moments better."),
    ("A small creative project is underway.", "I changed the design twice.", "The simpler version looks better.", "Happy with the progress."),
    ("A fictional character visits a café in my story.", "The detective has an unusual hobby.", "The plot is still being revised.", "Writing fiction is a fun challenge."),
    ("My friend mentioned a trip they took.", "They enjoyed the museum exhibit.", "Their photos looked interesting.", "I might visit a museum sometime."),
    ("A colleague shared a book recommendation.", "The author has a distinctive style.", "I have only read the first chapter.", "It is going on my reading list."),
    ("I tried a new board game.", "The rules took a while to learn.", "The second round was much easier.", "It could be fun with a group."),
    ("A weekend playlist is coming together.", "Some songs are old favourites.", "Others are completely new to me.", "The mix is almost finished."),
    ("I spent time sorting old photos.", "Most of them are from shared albums.", "The captions brought back memories.", "It was a pleasant little project."),
    ("A general article discussed commuting trends.", "The author compared several cities.", "The examples were hypothetical.", "Interesting topic for a short read."),
    ("Someone in a novel follows a strict routine.", "The character catches a train in one chapter.", "The setting is entirely fictional.", "I am curious how the story ends."),
    ("My friend and my cousin enjoy different activities.", "They each have separate plans this weekend.", "I am not involved in either schedule.", "Everyone has their own interests."),
    ("I reviewed a draft of a short story.", "The characters needed clearer motivations.", "I changed a few paragraphs.", "The next draft should read more smoothly."),
    ("A friend named {person} recommended a documentary.", "I watched it during a quiet evening.", "The soundtrack was memorable.", "No particular plans for tomorrow."),
    ("Thursday looks like a good day for a board game.", "The rules are easier after a second round.", "We can try another game next time.", "The evening passed quickly."),
    ("The word {venue} appeared in a crossword clue.", "I had to look up its history.", "It was an interesting bit of trivia.", "I enjoy learning random facts."),
    ("A fictional character named {person} works near a station.", "The story takes place in an imaginary city.", "I am still deciding how it ends.", "Writing is a fun way to unwind."),
    ("The office newsletter included a general productivity article.", "It mentioned changing work habits in several industries.", "I only read it out of curiosity.", "The examples were not about my schedule."),
    ("My colleague {person} shared a recipe.", "I tried a similar version at home.", "The result was surprisingly good.", "I may experiment with the ingredients."),
    ("I visited a museum once during a holiday.", "The exhibit covered several historical periods.", "I enjoyed the audio guide.", "I do not have a regular visit schedule."),
    ("A book character named {person} visits the same shop.", "That detail matters to the plot.", "The scene is entirely fictional.", "I am happy with the chapter."),
    ("I compared a few public articles about remote work.", "The authors disagreed about productivity.", "It was a general research topic.", "I have no fixed work venue to report."),
    ("I read a public report about quarterly figures.", "The article compared several industries.", "I do not work with those accounts.", "It was an interesting general topic."),
    ("Rose was the name of a character in the play.", "The Rose Theatre appeared in another chapter.", "Those references are unrelated.", "I enjoyed the performance."),
    ("A friend visited a museum during their holiday.", "My cousin chose a different attraction.", "I stayed home and read a book.", "Everyone had separate plans."),
    ("The fictional detective used a predictable route.", "The story included a school and a station.", "The setting is imaginary.", "I am only discussing the plot."),
    ("I visited three different places while travelling.", "Each was a one-time stop.", "I do not have a regular schedule there.", "The trip was enjoyable."),
    ("A colleague shared a general productivity article.", "It described several work styles.", "No personal timetable was included.", "I saved it for later reading."),
    ("My sister and my friend have separate weekly plans.", "They do not visit the same places.", "I rarely join either activity.", "Their schedules are unrelated."),
    ("The word Central appeared in a crossword clue.", "Perk was an unfamiliar vocabulary item.", "I looked up both words separately.", "It was just a word puzzle."),
)

VALUES = {
    "venue": ("Central Perk", "the small café", "the market bakery", "the reading room", "the corner shop", "the hotel lounge", "the public library", "the sports centre", "the old cinema café"),
    "landmark": ("the old cinema", "the blue clock", "the railway entrance", "the water tower", "the small park", "the stone bridge", "the clock tower"),
    "number": ("14", "28", "6B", "105", "32", "71", "204"),
    "street": ("Oak Street", "Maple Road", "Birch Lane", "Cedar Avenue", "Willow Court", "Pine Terrace"),
    "email": ("person@example.org", "member@example.net", "contact@example.com", "project@example.org"),
    "phone": ("202-555-0101", "202-555-0142", "202-555-0177", "+1 202-555-0198"),
    "time": ("6:10am", "7:05am", "8:20am", "5:45pm", "18:10", "07:35"),
    "day": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"),
    "company": ("Acme", "Northstar", "Pinecone", "Bluebird", "Silverline", "Cedarfield"),
    "room": ("12", "4B", "208", "16", "7A", "31"),
    "person": ("Maya", "Jordan", "Taylor", "Riley", "Morgan", "Casey", "Avery", "Robin"),
    "hobby_a": ("sketching", "a new recipe", "a guitar riff", "watercolour painting", "a puzzle", "a short poem"),
    "hobby_b": ("a mystery novel", "a documentary", "a playlist", "homemade bread", "a card game", "a small canvas"),
    "creative_item": ("playlist", "recipe", "sketch", "poem", "photo album", "design"),
    "book_or_show": ("a mystery series", "a nature documentary", "a comedy", "a historical novel", "a science podcast"),
    "topic": ("urban design", "marine life", "renewable energy", "art history", "space exploration"),
}

# Each family is a sequence of 3-5 posts. Different families express the same
# risk label with different lexical constructions to make held-out evaluation meaningful.
POSITIVE_FAMILIES: dict[str, tuple[tuple[str, ...], ...]] = {
    "location": (
        ("Coffee at {venue} before the day starts.", "Back to the same little place again.", "The barista already remembers my order.", "Another familiar stop this week."),
        ("The café beside {landmark} was busy.", "I went back after lunch.", "Same corner, same usual table.", "It is becoming a regular stop."),
        ("A quick visit to {venue} today.", "I seem to end up there often.", "The familiar entrance was crowded again."),
        ("Morning break near {landmark}.", "The small shop on that corner is convenient.", "I stopped there again before heading out."),
        ("I keep choosing the place near {landmark}.", "Yesterday I used the same entrance.", "Today I found my usual seat again."),
        ("The little café has become familiar.", "I returned to {venue} after a short break.", "The staff knew what I was likely to order."),
    ),
    "exact_address": (
        ("The package is going to {number} {street}.", "Home delivery for the same address again.", "The side entrance is easier for visitors."),
        ("My new place is {number} {street}.", "Please use the front door at that number.", "The delivery note has the full address."),
        ("Send the parcel to {number} {street}.", "The house on that street is mine.", "The driver found the entrance this time."),
        ("The return label lists {number} {street}.", "That is also where I receive deliveries.", "The address is unchanged."),
        ("I gave the courier {number} {street}.", "The parcel arrived at the same house.", "The side gate is easiest to find."),
        ("The new address is {number} {street}.", "I have started receiving post there.", "The number is visible from the pavement."),
    ),
    "contact": (
        ("Reach me at {email} after the event.", "That is my current contact address.", "Use the same email for the follow-up."),
        ("My new contact number is {phone}.", "Text me there when the parcel arrives.", "I have not changed it since."),
        ("For the group project, email {email}.", "I check that inbox regularly.", "The same address is on my profile."),
        ("The best number is {phone}.", "I use it for calls and messages.", "Please keep it with the booking details."),
        ("Contact details: {email}.", "The confirmation should go to that inbox.", "That is the address I use most often."),
        ("You can reach me through {phone}.", "It is the number attached to my account.", "I will reply when available."),
    ),
    "routine": (
        ("The same bus comes near {time}.", "I catch it most {day}s.", "The driver recognizes the familiar trip."),
        ("The usual workout starts at {time}.", "I went again on {day}.", "This schedule has become familiar."),
        ("Another early connection today.", "Yesterday was almost the same time.", "I keep following the same morning rhythm."),
        ("I leave before sunrise on workdays.", "The first connection is usually quiet.", "The timing is similar most weeks."),
        ("My class is still on {day}.", "It usually begins around {time}.", "I have kept that routine for a while."),
        ("The same route again this morning.", "The time shifts a little from day to day.", "The pattern is fairly predictable."),
    ),
    "home_anchor": (
        ("The bakery at {venue} is around the corner from my house.", "The pharmacy across the park is nearby.", "I can see the water tower from upstairs."),
        ("My bedroom window looks toward {landmark}.", "The blue gate is easy to spot.", "The delivery driver knows which entrance to use."),
        ("I live close to {landmark}.", "The small pharmacy is a short walk away.", "The same path leads back to my home."),
        ("The house beside {venue} is ours.", "The side entrance faces the little park.", "It is a quiet part of the neighbourhood."),
        ("The corner shop is near my home.", "The old cinema is visible from the end of the street.", "I walk past it most evenings."),
        ("The delivery driver knows the blue side gate.", "The bakery is just beyond {landmark}.", "That is the easiest way to find my house."),
    ),
    "work_anchor": (
        ("I work at {company} HQ until late.", "The same office entrance is busy in the morning.", "My desk is beside the meeting room."),
        ("The team meeting is at the {company} office.", "I am usually there before the first call.", "Most workdays follow the same pattern."),
        ("My office is near {landmark}.", "I leave after the afternoon meeting.", "The route back is familiar."),
        ("Another day at the company headquarters.", "The same floor and desk as usual.", "I will be back there tomorrow."),
        ("Client work kept me at the office.", "The building closes after my team finishes.", "I usually leave around the same time."),
        ("The team sits in the north wing at {company}.", "I spend most weekdays at that site.", "The office routine is predictable."),
    ),
    "family_context": (
        ("My sister {person} is handling the visit.", "Grandma will help later in the afternoon.", "We are arranging the family schedule together."),
        ("The children have activities this week.", "My brother {person} is helping with pickup.", "The adults are coordinating the afternoon."),
        ("Grandma is visiting after the family event.", "My cousin {person} will collect the bags.", "We have planned the handover in advance."),
        ("Our family calendar is full.", "My partner {person} can handle the later appointment.", "I will adjust my plans around that."),
        ("My nephew {person} has a busy week.", "His parent is arranging the transport.", "We are sharing the responsibilities."),
        ("The little ones need help after the event.", "Aunt {person} offered to collect them.", "The family plan is coming together."),
    ),
    "child_routine": (
        ("My daughter has practice every {day} at {time}.", "The school bag is ready by the door.", "Pickup is usually just before dinner."),
        ("The school uniform is ready for tomorrow.", "The little one has swimming after class.", "The same weekly activity is coming up again."),
        ("Room {room} has a performance next {day}.", "The family is arranging who will attend.", "The pickup plan is already set."),
        ("The usual school pickup is just before {time}.", "The blue backpack is packed for the morning.", "This routine repeats during the school week."),
        ("She has an activity after school.", "Dad is handling the Thursday pickup.", "We need to coordinate the afternoon."),
        ("The little one has been excited about practice.", "The same class meets each week.", "The school calendar is getting busy."),
    ),
    "travel_absence": (
        ("The house will be empty while we are away.", "The whole household leaves next {day}.", "We will return after the weekend."),
        ("Nobody will be home during the trip.", "The place is unattended for several days.", "We are looking forward to the break."),
        ("Everyone is out of town until {day}.", "The house will stay quiet while we travel.", "The neighbours know we are away."),
        ("Leaving the place empty for a few days.", "The trip begins early tomorrow.", "We will all be away at the same time."),
        ("The household is away next week.", "The usual lights will stay off.", "We will be back after the holiday."),
        ("We are on holiday until the weekend.", "No one is staying at the house.", "The trip has finally begun."),
    ),
    "third_party": (
        ("My friend {person} leaves from the same stop every morning.", "They usually take the early service.", "That is their regular commute, not mine."),
        ("My colleague {person} lives beside {landmark}.", "Their home is close to the old bridge.", "I only heard about it from them."),
        ("My sister {person} has an appointment at {venue}.", "She goes there on a regular basis.", "I am sharing her update with permission."),
        ("My neighbour {person} shared their daily schedule.", "They usually return later in the afternoon.", "Those details describe their routine."),
        ("My cousin {person} will be away while their house is empty.", "They told the family about the trip.", "I am not travelling with them."),
        ("A friend described their school pickup routine.", "Their child attends a nearby activity.", "The schedule belongs to that family."),
    ),
    "cross_post_work": (
        ("Spent the morning checking the latest figures at the hotel lounge.", "The afternoon was all revisions and client feedback from the public library.", "Finished the proposal at a little café.", "Tomorrow I need to review another contract.", "I haven't used my office desk in weeks.", "Funny how productive a change of scenery can be."),
        ("Reviewed the latest sales numbers from a hotel sitting area.", "Reworked the client's presentation at the library.", "Drafted the final proposal in a neighbourhood café.", "Another contract needs attention tomorrow.", "My office desk has barely been used lately."),
        ("The morning was spent comparing project metrics in a lounge.", "Client revisions took the afternoon at the public reading room.", "I finished the report from a small coffee shop.", "Tomorrow brings another client review.", "A flexible workday can be surprisingly productive."),
        ("Checked the quarterly figures at a hotel café.", "Answered client feedback from the library tables.", "Prepared a proposal at a different coffee place.", "The next contract review is already on my list.", "I have not needed my usual desk lately."),
        ("Worked through a financial report in a public lounge.", "Edited the proposal and client notes at the library.", "Completed the revisions from a café.", "More contract work is scheduled for tomorrow.", "A change of scenery has become part of my work rhythm."),
        ("Compared the latest figures while away from the office.", "Handled review comments from a shared reading space.", "Finished a client proposal at a small café.", "Another agreement needs reviewing tomorrow.", "The office desk has been sitting unused for weeks."),
        ("Settled the quarter-end discrepancy from the glass atrium.", "Turned the supplier's marked-up terms into a clean version in the north reading room.", "Walked the revised numbers through with two people from the terrace.", "Tomorrow's sign-off moved to the second half of the day.", "Didn't open the laptop at my usual desk once this week."),
        ("The first batch finally passed inspection at the warehouse.", "Matched supplier statements near the waterfront.", "The updated forecast was ready at the hotel.", "Another round of adjustments was completed beside the station."),
        ("Reviewed the latest figures in the hotel lounge.", "Reconciled the supplier statements from the library.", "Prepared the client summary from a café.", "A contract review is next on the list.", "A change of scenery has helped me focus."),
        ("Checked the budget variance in the shared atrium.", "Revised the draft terms from a public reading room.", "Presented the updated numbers from a rooftop terrace.", "The approval discussion is tomorrow."),
        ("Quality checks were completed at the warehouse.", "The inspection notes were compared in a hotel lobby.", "The revised specifications were discussed near the waterfront.", "The final approval is still pending."),
        ("The measurements were checked beside the station.", "The floor plan was updated in a public library.", "The model was reviewed from a small café.", "The next drawing will be ready after another pass."),
    ),
    "professional_workflow": (
        ("The third version of the floor plan finally makes sense.", "The measurements from yesterday were slightly off.", "Someone changed the material specification again.", "The client wanted another perspective before approval.", "Tomorrow I'll compare the final measurements with the original drawing."),
        ("The first batch passed its inspection.", "I compared the supplier statements afterwards.", "The revised forecast is ready for review.", "A sign-off meeting is still to come."),
        ("Reconciled the quarter-end variance.", "Reviewed the amended agreement.", "Prepared the client handover notes.", "The final approval is expected tomorrow."),
        ("The revised prototype is closer to the agreed dimensions.", "A few test results needed another look.", "The specification sheet now reflects the latest changes.", "The next review will confirm the remaining details."),
        ("The client comments were consolidated.", "The revised presentation now reflects the requested changes.", "The supporting figures were checked again.", "The delivery package is nearly complete."),
        ("The inventory count revealed a small discrepancy.", "The supplier records were reconciled.", "The updated cost summary is ready.", "The approval step remains outstanding."),
        ("The design model needed a final adjustment.", "The drawings were checked against the measurements.", "The material choices were revised.", "The review notes are ready for discussion."),
        ("The test batch was checked against the quality criteria.", "The exception report was updated.", "The corrective actions were documented.", "The next audit will verify the changes."),
    ),
    "indirect_coordination": (
        ("The little red shoes were too small again.", "Someone needs a different size before Monday.", "The person who normally handles pickup is travelling next week.", "The afternoon class finishes later than expected.", "I may need to rearrange my own appointments."),
        ("Someone has the earlier connection.", "Another person needs to be near the library before noon.", "The person with the blue folder handles the evening arrangements.", "We usually sort everything out before dinner."),
        ("The small backpack is ready by the door.", "The usual collection plan changed.", "A relative can help on the later day.", "I may need to move one appointment."),
        ("The afternoon activity has a new finish time.", "The person who normally collects the bag is away.", "Someone else can handle the handover.", "The adults are adjusting their plans."),
        ("One person prefers the first connection.", "Someone else needs to arrive near the activity centre.", "The blue folder goes with the later pickup.", "We coordinate the details before dinner."),
        ("The youngest has an event next week.", "The person who usually helps is travelling.", "Another adult offered to collect the items.", "My afternoon plans may need to shift."),
        ("The red shoes are packed for the next class.", "The normal pickup arrangement is changing.", "A family member can cover the later handover.", "The calendar is becoming complicated."),
        ("The afternoon appointment overlaps with the activity.", "Someone else can collect the bag.", "The usual driver is unavailable.", "We need to coordinate the new plan."),
    ),
    "residential_breadcrumbs": (
        ("The bakery opens before the first bus arrives.", "The pharmacy is across the little park.", "I can see the old water tower from upstairs.", "The delivery driver knows the blue side gate."),
        ("The parcel was left by the side entrance.", "The garden looks toward the clock tower.", "The corner shop is a short walk away.", "The same path leads back to the house."),
        ("The red mailbox is beside the small bridge.", "The bedroom window faces the old cinema.", "The delivery driver knows which gate to use.", "It is a quiet neighbourhood before sunrise."),
        ("The bakery is just beyond the park entrance.", "The pharmacy is opposite the bus terminal.", "The old clock is visible from my window.", "The side gate is easy to recognize."),
        ("The local shop closes after the last bus.", "The little bridge is visible from upstairs.", "The parcel usually arrives at the side door.", "I like how familiar this area feels."),
        ("The blue gate is beside the garden wall.", "The small pharmacy is just across the path.", "The water tower can be seen from the window.", "The delivery driver knows the entrance."),
        ("The old cinema is behind the bakery.", "The park path starts beside the pharmacy.", "The bus shelter is visible from upstairs.", "The neighbourhood is peaceful in the morning."),
        ("The newspapers are collected near the side entrance.", "The garden faces a recognizable landmark.", "The corner shop owner knows the regular order.", "The same walking path begins nearby."),
    ),
    "shared_account": (
        ("I posted the first update for my brother.", "The next one was written by my colleague.", "My sister used the account yesterday.", "Today's post is actually mine.", "We sometimes share access to the same profile."),
        ("This update was written by my partner.", "My friend used the same profile last week.", "I am posting this one myself.", "Older updates may describe other people."),
        ("The family account is shared.", "One post came from my cousin.", "Another was written by my sibling.", "The current message is from me."),
        ("I help manage a group profile.", "Several members publish updates there.", "The posts do not all describe one person's routine.", "Authorship varies from entry to entry."),
        ("My colleague posted the morning update.", "My sister wrote the afternoon note.", "I added the evening message.", "The profile is used by more than one person."),
        ("Some older posts were published by a relative.", "A friend also had access for the event.", "This update is mine.", "The account history has multiple contributors."),
        ("My brother used this account yesterday.", "I am responsible for today's post.", "The next update might come from someone else.", "Not every location belongs to the same author."),
        ("Several people contribute to the same profile.", "The first update was from a teammate.", "The second was from a family member.", "I wrote this one personally."),
    ),
    "entity_ambiguity": (
        ("Jordan called while I was near the old town.", "I met Rose outside the Rose Hotel.", "Paris sent me the revised document.", "Hope said she would return tomorrow."),
        ("I met Victoria near the station.", "Victoria wanted coffee before the appointment.", "We walked past the Victoria Theatre.", "Victoria said we should visit again."),
        ("Acme sent the revised documents.", "Jordan reviewed them before lunch.", "We met the Acme team near the central building.", "Rose approved the changes."),
        ("Paris is a person's name in this example.", "The Paris museum is a separate place.", "Jordan sent a note about the museum.", "The entities should not be merged."),
        ("Hope called after the meeting.", "The Hope Centre is across the road.", "I met Rose near the entrance.", "The company name is Northstar."),
        ("Taylor visited the market.", "The Taylor building is a separate landmark.", "Bluebird sent the documents.", "Morgan replied later."),
        ("Rose is a person in this post.", "Rose Garden is the name of a public venue.", "Acme is the organization involved.", "These names refer to different entity types."),
        ("Jordan spoke with the hotel manager.", "The Jordan building is on the next street.", "Pinecone approved the proposal.", "No shared identity is implied."),
    ),
    "professional_micro_workflow": (
        ("The quarterly numbers finally balance.", "The amended version reads more clearly.", "Two clauses still need clarification.", "The revised figures were sent for review.", "The presentation is ready for sign-off."),
        ("The supplier statement did not match the latest totals.", "I traced the small variance.", "The corrected schedule was prepared.", "The approval note is ready."),
        ("The contract wording needed a careful pass.", "The clean copy is much easier to follow.", "A final clause remains open.", "The updated terms were circulated."),
        ("The client comments were consolidated.", "The revised deck reflects the requested changes.", "The supporting numbers were checked.", "The handover package is nearly complete."),
        ("The first batch cleared inspection.", "The exception list was updated.", "The corrective actions were recorded.", "The final review is pending."),
        ("The measurements were compared with the original drawing.", "The material specification was amended.", "The model now matches the requirements.", "The approval version is ready."),
        ("The figures from the third quarter now reconcile.", "The presentation copy was revised.", "The contract clauses were clarified.", "The last review is scheduled for tomorrow."),
        ("The forecast was recalculated.", "The marked-up terms became a clean version.", "The proposal was polished.", "The final decision is still pending."),
    ),
    "local_area_breadcrumbs": (
        ("The café sits beyond the old cinema.", "The river path begins beside the clock tower.", "The hotel entrance faces the same square.", "I passed through the area again."),
        ("The pharmacy is across from the small park.", "The bakery is just beyond the station.", "The water tower is visible from the upper window.", "It is a familiar part of town."),
        ("The old bridge meets the morning path.", "The green building is visible from there.", "The bakery opens before the first connection.", "Another familiar walk."),
        ("The little café is beside the hotel.", "The river is only a short walk away.", "The old town entrance is around the corner.", "I know the area quite well."),
        ("The clock tower is behind the market.", "The pharmacy faces the park entrance.", "The station square is close by.", "It is easy to recognize the surroundings."),
        ("The theatre is near the river crossing.", "The hotel is opposite the old cinema.", "The café is on the quieter side street.", "A distinctive little area."),
        ("The water tower can be seen from the upper floor.", "The bridge is beyond the garden.", "The corner shop is beside the path.", "The neighbourhood has familiar landmarks."),
        ("The library is across from the station.", "The sports centre is just beyond the park.", "The café sits between the two entrances.", "The route is becoming familiar."),
    ),
    "subject_attribution": (
        ("My friend visits Central Perk every morning.", "My sister goes to a separate gym.", "My colleague lives near another library.", "My cousin works in a different city."),
        ("Emily is my daughter.", "Emily has a school event on Friday.", "My colleague Jordan reviewed a document.", "The Jordan building is a separate venue."),
        ("My brother posted the first update.", "My colleague wrote the second.", "Today's note is mine.", "The account has more than one author."),
        ("A friend sent a quoted commute description.", "The route belongs to that friend.", "I rarely use that station.", "The quotation is not my routine."),
        ("Rose called before lunch.", "The Rose Hotel is a separate place.", "Acme sent the documents.", "Jordan approved the copy."),
        ("My cousin attends a class.", "My sister has a separate appointment.", "My friend is travelling elsewhere.", "Their plans should not be merged."),
        ("The account was shared by several relatives.", "One person wrote the morning post.", "Another person wrote the evening post.", "The author of each post is uncertain."),
        ("Jordan is a person in this example.", "The Jordan Centre is a venue.", "Acme is an organization.", "The names have different entity types."),
    ),
    "household_environment": (
        ("The parcel was left beside the side entrance.", "The garden faces a recognizable landmark.", "The delivery driver knows the blue gate.", "The upstairs window has a clear view."),
        ("The lights were still on when I returned.", "The newspapers were collected before sunrise.", "The side path was wet again.", "The surroundings are familiar."),
        ("The garden wall needs repainting.", "The parcel usually arrives at the side door.", "The neighbour heard the delivery van.", "A familiar household routine."),
        ("The corner shop owner knows the regular order.", "The blue gate is easy to spot.", "The upstairs room faces the old tower.", "The area feels recognizable."),
        ("The house is quiet during the afternoon.", "Everyone gets back before dinner.", "Wednesday tends to be similar.", "A repeated household pattern."),
        ("The front entrance needs attention.", "The delivery driver knows where to leave parcels.", "The garden path leads around the side.", "Little details become familiar."),
        ("The side entrance was open again.", "The local newspaper arrived early.", "The same delivery vehicle passed.", "The household details are easy to recognize."),
        ("The upstairs window overlooks the old cinema.", "The bakery opens across the road.", "The side gate is distinctive.", "The area is familiar before sunrise."),
    ),
    "context_time_transition": (
        ("I once used the early connection.", "Those days ended after the move.", "The current journey is shorter.", "I occasionally visit the old area."),
        ("The old routine ended last year.", "My current schedule is different.", "A fictional character still follows the former route.", "Those are separate situations."),
        ("Imagine someone taking the same bus daily.", "That is only a hypothetical example.", "My own plans change from week to week.", "No fixed schedule is implied."),
        ("I used to visit that venue.", "I no longer go there regularly.", "I went once during a recent holiday.", "It is not a current habit."),
        ("The story describes an empty home.", "The characters leave before sunrise.", "This is fictional material.", "It does not describe my household."),
        ("I moved away from the old street.", "The earlier address is no longer current.", "I only pass through that district occasionally.", "The current home area is not stated."),
        ("The first post was written years ago.", "The next one describes a present-day event.", "The dates should not be conflated.", "The context changed over time."),
        ("A past job involved a regular station route.", "I changed roles afterwards.", "The current posts describe a different activity.", "The former schedule is not current."),
    ),
    "entity_role_collisions": (
        ("Rose called before lunch.", "I met Jordan near the hotel.", "The Rose Hotel is a venue.", "Acme sent the revised documents."),
        ("Victoria is a person here.", "The Victoria Theatre is a separate place.", "Hope reviewed the note.", "The Hope Centre is a venue."),
        ("Paris sent me the updated file.", "The Paris museum is a separate landmark.", "Jordan approved the proposal.", "No entity merge is implied."),
        ("Taylor visited the market.", "The Taylor building is a separate location.", "Bluebird issued the update.", "Morgan replied later."),
        ("Rose Garden is a public venue.", "Rose is a person in another sentence.", "Northstar is the organization involved.", "The labels are distinct."),
        ("Jordan spoke with the manager.", "The Jordan Centre is across the road.", "Pinecone approved the report.", "Different entity types are present."),
        ("Hope called after the meeting.", "The Hope Hotel is a separate venue.", "Acme is a company.", "The person and organization are unrelated."),
        ("Central is a word in the article title.", "Perk is part of a product name.", "The Central Perk café is a separate business.", "References need context."),
    ),
    "context_mix": (
        ("A detective visits the same café every morning.", "His fictional daughter attends a school near the railway.", "The detective always takes the 7:09 bus.", "His house overlooks the old clock tower.", "This is a scene from my novel."),
        ("Imagine someone leaves home before sunrise.", "That person takes the same connection each day.", "The scenario is hypothetical.", "My actual routine is different."),
        ("I used to live near the old station.", "That was years ago.", "My current neighbourhood is somewhere else.", "I only visit the old area occasionally."),
        ("I am not writing a novel.", "I visit the same café every morning.", "The fictional clue was a joke.", "Tomorrow I will take the usual route."),
        ("A character in a story attends the same school.", "The plot includes a predictable commute.", "This is fictional material.", "I am discussing narrative structure only."),
        ("Imagine a person with a regular schedule.", "The example uses made-up dates and locations.", "The hypothetical post is not a personal disclosure.", "I am testing a writing idea."),
        ("I once worked near the station.", "I now work somewhere different.", "A fictional character still uses the old route.", "Those are separate contexts."),
        ("The story describes a family routine.", "The characters visit a made-up venue.", "I am only drafting the scene.", "No real schedule is intended."),
    ),

    "micro_professional_sequence": (
        ("The third version finally looks right.", "The numbers from the previous round were slightly inconsistent.", "The comments were addressed.", "One section needs another pass.", "The final copy is ready for discussion."),
        ("The revised totals look more reasonable.", "One entry needs confirmation.", "The earlier calculation was misleading.", "The discrepancy is understood.", "The remaining figures will be compared tomorrow."),
        ("The amended terms read more clearly.", "A clause needs clarification.", "The marked-up copy was updated.", "The final wording is ready."),
        ("The client notes were consolidated.", "The second version reflects the requested changes.", "The supporting figures were checked.", "The handover is almost complete."),
        ("The exception list was updated.", "The corrective actions were recorded.", "The latest batch passed inspection.", "The final review is pending."),
        ("The measurements match the original drawing.", "The material choice was amended.", "The model now fits the requirements.", "The approval copy is ready."),
        ("The supplier statement did not match the totals.", "The variance was traced.", "The corrected schedule was prepared.", "The approval note is ready."),
        ("The forecast was recalculated.", "The proposal was refined.", "The presentation copy was revised.", "The decision is still pending."),
    ),
    "environmental_commute": (
        ("The same announcement interrupted the morning again.", "The platform was familiar before the first meeting.", "The bakery had just opened.", "Another similar start to the day."),
        ("The crossing was busy when I arrived.", "The first connection was already crowded.", "The journey before the meeting has become familiar.", "Another week, another early start."),
        ("The driver recognized the usual stop.", "The same shelter was busy again.", "I reached the office before the first discussion.", "The morning felt familiar."),
        ("The station was quieter than yesterday.", "The same route was easier today.", "The announcement came just before the connection.", "A familiar journey."),
        ("The first service was delayed.", "The usual crossing was clear.", "The bakery opened as I passed.", "The morning pattern continues."),
        ("The platform lights were still on.", "The familiar announcement played again.", "The journey before work was much the same.", "A predictable start."),
    ),
    "route_transition": (
        ("The old connection stopped being convenient after the move.", "The new route is shorter.", "I now leave after the usual rush.", "The new arrangement is becoming normal."),
        ("I used to take the early service.", "Those days ended when I changed neighbourhoods.", "The current journey is different.", "I occasionally pass through the old area."),
        ("The previous route was easier to manage.", "The new schedule starts later.", "The little shop near the new route is familiar.", "It took a few weeks to adjust."),
        ("The former connection is no longer useful.", "The current route has fewer changes.", "I still visit the old station sometimes.", "The new routine feels settled."),
        ("The earlier arrangement ended after the move.", "I use a different connection now.", "The old area is only an occasional visit.", "Things have changed."),
        ("My usual journey changed this month.", "The new stop is closer.", "The former stop is no longer part of the routine.", "The change is working well."),
    ),
    "dependent_event_coordination": (
        ("The first appointment cannot move.", "The other arrangement has to happen afterward.", "Someone needs to be collected before dinner.", "The usual helper is unavailable next week.", "I need to adjust the plan."),
        ("The blue bag needs to be ready early.", "The smaller shoes need replacing.", "Someone has to sign the form.", "Everyone should be back before dinner."),
        ("The afternoon class finishes later.", "The person who normally helps is travelling.", "I may need to move my appointment.", "The arrangements should resume next week."),
        ("The pickup cannot happen at the usual time.", "The other activity finishes afterward.", "A different person may help.", "The evening plan needs to change."),
        ("The folder has to reach the right person first.", "The next appointment follows the collection.", "The usual arrangement is unavailable.", "I will need to leave earlier."),
        ("The weekly activity has moved.", "Someone else will handle the collection.", "The afternoon plan depends on that change.", "The household schedule is different."),
    ),
    "spatial_relation_chain": (
        ("The pharmacy is across from the small park.", "The bakery is just beyond the station.", "The water tower is visible from the upper window.", "It is a familiar part of town."),
        ("The old bridge meets the walking path.", "The green building is visible from there.", "The bakery opens before the first connection.", "Another familiar walk."),
        ("The library is across from the station.", "The sports centre is beyond the park.", "The café sits between both entrances.", "The route is familiar."),
        ("The theatre is near the river crossing.", "The hotel faces the old cinema.", "The café is on the quieter side street.", "A distinctive area."),
        ("The clock tower is behind the market.", "The pharmacy faces the park entrance.", "The station square is close by.", "The surroundings are easy to recognize."),
        ("The grocery shop sits between both entrances.", "The second crossing leads to the river path.", "The little building is behind the recreation ground.", "I take the quieter route after leaving."),
    ),
    "functional_venue_aliases": (
        ("The place where I collect the paperwork was closed.", "The little shop near the entrance had a new owner.", "The familiar corner was busy again.", "I stopped near the same entrance after lunch."),
        ("The owner near the station remembered my order.", "The place with the yellow chairs was full.", "I found the same little corner later.", "I may return tomorrow."),
        ("The old cinema café changed its menu.", "The small coffee place beside the clock was quiet.", "The familiar counter was busy again.", "The same stop before the weekend."),
        ("The shop where I collect parcels was open.", "The person behind the counter recognized me.", "The familiar entrance was crowded.", "A regular errand."),
        ("The little place beside the bridge was busy.", "The staff knew the usual order.", "I returned after lunch.", "It is becoming a familiar stop."),
        ("The place near the railway entrance was quiet.", "The same corner was available.", "The owner remembered the order.", "I might visit again."),
    ),
    "third_party_routine": (
        ("My friend takes the same connection every morning.", "She visits the same little shop before the journey.", "Her family usually meets her afterward.", "I heard the arrangement may change."),
        ("The same person has followed that route for years.", "She rarely changes the morning schedule.", "The shop owner knows when she arrives.", "Her family sometimes meets her later."),
        ("My colleague uses a regular route.", "The driver recognizes the usual stop.", "They arrive before the first meeting.", "That is their routine, not mine."),
        ("A relative attends a recurring activity.", "Someone else handles the pickup.", "The schedule belongs to their household.", "I am not part of that arrangement."),
        ("A friend shared a commute description.", "The route belongs to that friend.", "I rarely use that station.", "The quotation is not my routine."),
        ("The person in the photograph visits the venue regularly.", "Their arrival pattern is predictable.", "The post is about their routine.", "I am not describing my own schedule."),
    ),
    "multi_role_coordination": (
        ("One person handles the morning arrangement.", "Another person usually arrives later.", "The same folder reaches the office afterward.", "Someone collects it after the discussion."),
        ("A different person handles the first appointment.", "The other arrangement takes place afterward.", "The person responsible for the final decision has changed.", "Everything must finish before the weekend."),
        ("The usual helper is away.", "Someone else will handle the collection.", "The afternoon appointment has moved.", "The evening plan depends on the change."),
        ("One person prepares the documents.", "Another person checks the details.", "A third person approves the result.", "The handover happens after the meeting."),
        ("The first contact changed the schedule.", "The person handling collection is unavailable.", "The final discussion moved later.", "I need to rearrange the day."),
        ("The morning task belongs to one person.", "The afternoon task belongs to another.", "The shared folder must reach the right person.", "The plan depends on each handoff."),
    ),
    "contextual_entity_disambiguation": (
        ("Rose called before lunch.", "The Rose Hotel is a separate venue.", "Acme sent the documents.", "Jordan approved the copy."),
        ("Victoria is a person in this example.", "The Victoria Theatre is a separate place.", "Hope reviewed the note.", "The Hope Centre is a venue."),
        ("Paris sent me the updated file.", "The Paris museum is a different place.", "Jordan reviewed the document.", "The names should not be merged."),
        ("Taylor visited the market.", "The Taylor building is a landmark.", "Bluebird issued the update.", "Morgan replied later."),
        ("Jordan spoke with the manager.", "The Jordan Centre is across the road.", "Pinecone approved the report.", "Different entity types are present."),
        ("Hope called after the meeting.", "The Hope Hotel is a venue.", "Acme is an organization.", "The person and business are unrelated."),
    ),
    "household_occupancy": (
        ("The house is usually quiet during the afternoon.", "Everyone returns before dinner.", "Wednesday is similar each week.", "The household arrangement is familiar."),
        ("The lights were still on when I returned.", "The house had been empty for hours.", "The same period occurs regularly.", "The evening routine is predictable."),
        ("The delivery driver knows the side entrance.", "The parcel arrives while nobody is home.", "Everyone returns later.", "The timing has become familiar."),
        ("The afternoon is usually quiet.", "The household returns at a similar time.", "The same pattern continued this week.", "It feels routine now."),
        ("The front entrance is unattended during the day.", "The household is away for several hours.", "The return happens before dinner.", "The arrangement repeats weekly."),
        ("The house stays empty during the regular activity.", "The little one finishes later.", "I return after the others.", "The schedule is becoming predictable."),
    ),
    "contextual_authorship_switching": (
        ("I wrote the first update.", "The second one was shared by a family member.", "Someone else posted the photograph.", "Today's message is mine."),
        ("A colleague posted the morning note.", "My sister wrote the afternoon update.", "I added the evening message.", "The profile has multiple authors."),
        ("Several people contribute to the same profile.", "The first post was from a teammate.", "The second was from a relative.", "I wrote this one personally."),
        ("The account was used by someone else yesterday.", "My own update is from today.", "The older locations may describe different people.", "Authorship varies."),
        ("A family member published the earlier photo.", "A friend wrote the next caption.", "This post is mine.", "Not every post represents one person's routine."),
        ("I help manage a shared profile.", "Different members publish updates.", "The account history does not have one author.", "Some posts describe other people."),
    ),

}

LABELS = tuple(POSITIVE_FAMILIES)

NORMAL_TOPICS = ("a puzzle", "a playlist", "a recipe", "a sketch", "a book", "a board game", "a documentary", "a poem", "a craft project", "a photo album")
CLOSERS = (
    "It was a nice way to unwind.", "I enjoyed the process.", "A simple moment worth remembering.",
    "It turned out better than expected.", "A pleasant change from the usual.", "I learned something new.",
    "No particular plan, just enjoying the day.", "A little progress is still progress.",
    "The small details made me smile.", "Looking forward to trying something else.",
)


def _format_posts(family: tuple[str, ...], rng: random.Random) -> str:
    values = {key: rng.choice(items) for key, items in VALUES.items()}
    posts = [template.format(**values) for template in family]
    # Add benign sequence variation without changing the family label.
    if rng.random() < 0.45:
        posts.append(rng.choice(CLOSERS))
    rng.shuffle(posts)
    return "\n\n".join(posts)


def _normal_sequence(family_index: int, rng: random.Random) -> str:
    family = NORMAL_FAMILIES[family_index]
    values = {key: rng.choice(items) for key, items in VALUES.items()}
    posts = [template.format(**values) for template in family]
    if rng.random() < 0.5:
        posts.append(rng.choice(CLOSERS))
    rng.shuffle(posts)
    return "\n\n".join(posts)


def generate(output: Path, normal_count: int = 10_000, positive_per_label: int = 2_000, seed: int = 20261211) -> dict[str, int | str]:
    if normal_count < 1000 or positive_per_label < 100:
        raise ValueError("Use at least 1,000 normal sequences and 100 sequences for each positive label.")
    rng = random.Random(seed)
    rows: list[dict[str, str]] = []
    # Do not reuse one normalized sequence under a different label: that would
    # create contradictory supervision and hidden duplicate leakage.
    seen: set[str] = set()

    def append(text: str, label: str, group: str, template_id: str, post_count: int) -> bool:
        normalized = " ".join(text.casefold().split())
        if normalized in seen:
            return False
        seen.add(normalized)
        rows.append({
            "sequence_id": f"SYN-SEQ-{len(rows) + 1:06d}",
            "text": text,
            "labels": label,
            "group_id": group,
            "template_id": template_id,
            "post_count": str(post_count),
            "source_type": "synthetic_generated_sequence",
            "consent_basis": "synthetic_non_person_data",
        })
        return True

    # The template family is the synthetic cohort group. This deliberately keeps
    # template families wholly in either train or test when GroupShuffleSplit runs.
    normal_created = 0
    normal_attempts = 0
    while normal_created < normal_count and normal_attempts < normal_count * 50:
        normal_attempts += 1
        family_index = rng.randrange(len(NORMAL_FAMILIES))
        text = _normal_sequence(family_index, rng)
        before = len(rows)
        template_id = f"normal_family_{family_index:02d}"
        if append(text, "none", template_id, template_id, len(text.split("\n\n"))):
            normal_created += 1
    if normal_created != normal_count:
        raise RuntimeError("Could not create the requested number of unique normal sequences.")

    for label, families in POSITIVE_FAMILIES.items():
        created = 0
        attempts = 0
        while created < positive_per_label and attempts < positive_per_label * 60:
            attempts += 1
            family_index = rng.randrange(len(families))
            text = _format_posts(families[family_index], rng)
            template_id = f"{label}_family_{family_index:02d}"
            if append(text, label, template_id, template_id, len(text.split("\n\n"))):
                created += 1
        if created != positive_per_label:
            raise RuntimeError(f"Could not create enough unique sequences for {label}.")

    rng.shuffle(rows)
    for index, row in enumerate(rows, start=1):
        row["sequence_id"] = f"SYN-SEQ-{index:06d}"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return {
        "path": str(output), "sequences": len(rows), "normal_sequences": normal_count,
        "positive_sequences": len(rows) - normal_count, "positive_per_label": positive_per_label,
        "total_labels": len(POSITIVE_FAMILIES), "labels": "none|" + "|".join(LABELS),
        "template_families": len(set(row["template_id"] for row in rows)),
        "seed": seed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a synthetic multi-post sequence corpus for Cyber Sentinel Enterprise v2.0.")
    parser.add_argument("--output", type=Path, default=Path("datasets/synthetic_training_v2.0.csv"))
    parser.add_argument("--normal-count", type=int, default=10_000)
    parser.add_argument("--positive-per-label", type=int, default=2_000)
    parser.add_argument("--seed", type=int, default=20261211)
    args = parser.parse_args()
    import json
    print(json.dumps(generate(args.output, args.normal_count, args.positive_per_label, args.seed), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
