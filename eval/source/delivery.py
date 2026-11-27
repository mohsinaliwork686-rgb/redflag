from build import T, a, c, g, n, s

T(
    "When will QC-31244 arrive?",
    "Rosa Delgado",
    ("delivery", "low", False, "one question, answered in under two hours"),
    [
        c("03 12:20", "email", "Hi, I ordered a rear light and a bell on Monday (QC-31244). When should it arrive? Rosa"),
        g("03 14:00", "Jess Okoro", "Online orders"),
        a("03 14:05", "Jess Okoro", "email", "Hi Rosa, it was dispatched this morning by standard delivery, so it should be with you by Friday. The tracking link is in your dispatch email. Jess"),
        s("03 14:05", "solved"),
    ],
)

T(
    "Do you deliver to Orkney?",
    "Kirsty Munro",
    ("delivery", "low", False, "a delivery question, answered in half an hour"),
    [
        c("04 16:10", "web", "Do you deliver to Kirkwall in Orkney, and how long does it take?"),
        g("04 16:30", "Megan Hart", "Front desk"),
        a("04 16:34", "Megan Hart", "web", "Hi Kirsty, yes, we deliver to Orkney. Standard delivery takes 3 to 5 working days, plus 2 extra working days for the islands. Megan"),
        s("04 16:34", "solved"),
    ],
)

T(
    "Next-day delivery on a chain?",
    "Will Thornton",
    ("delivery", "low", False, "quick chat before the 2pm cut-off"),
    [
        c("11 13:25", "chat", "If I order a chain now will it come tomorrow?"),
        g("11 13:26", "Jess Okoro", "Online orders"),
        a("11 13:27", "Jess Okoro", "chat", "Hi Will, yes: choose next-day delivery (£9.95) and order before 2pm, and it'll arrive tomorrow."),
        c("11 13:28", "chat", "Great, ordering now, thanks."),
        s("11 13:35", "solved"),
    ],
)

T(
    "Left pedal won't screw in",
    "Matthew Ibbotson",
    ("delivery", "low", False, "a set-up question about a delivered bike, answered the next morning"),
    [
        c("07 18:40", "email", "My Quill Roam arrived today, thanks. Which way do the pedals go on? The left one won't screw in. Matthew"),
        g("08 10:20", "Sam Whitlock", "Front desk"),
        a("08 10:25", "Sam Whitlock", "email", "Hi Matthew, the left pedal has a reverse thread, so it tightens anticlockwise. They're marked L and R on the axle. Use the pedal spanner in the box and don't force it; if it still won't go in, bring the bike in and we'll fit it for free. Sam"),
        s("08 10:25", "solved"),
    ],
)

T(
    "Why was I charged for delivery?",
    "Nina Petrovic",
    ("delivery", "low", False, "a charge explained; the customer said thanks and the ticket was closed"),
    [
        c("09 19:30", "web", "Why was I charged £4.95 delivery? I thought delivery was free."),
        g("10 09:15", "Megan Hart", "Front desk"),
        a("10 09:20", "Megan Hart", "web", "Hi Nina, standard delivery is free on orders over £50, and your order came to £48. Bike delivery is always free, which may be what you saw. Megan"),
        s("10 09:20", "pending"),
        c("10 12:02", "web", "Fair enough, missed that. Thanks."),
        s("10 12:02", "open"),
        s("10 12:30", "solved"),
    ],
)

T(
    "Leave parcel with neighbour",
    "Patrick Moran",
    ("delivery", "low", False, "a delivery note added within two hours"),
    [
        c("12 07:50", "email", "Hi, I'm out all day tomorrow. Could the courier leave my parcel (QC-31580) with my neighbour at number 14? Patrick"),
        g("12 09:30", "Jess Okoro", "Online orders"),
        a("12 09:33", "Jess Okoro", "email", "Hi Patrick, I've added a note to the delivery asking the courier to leave it with number 14 if you're out. Jess"),
        s("12 09:33", "solved"),
    ],
)

T(
    "Tracking says delivered",
    "Tess Gilmore",
    ("delivery", "low", False, "found the parcel while still on the phone"),
    [
        c("16 15:40", "phone", "Phone call: tracking says her parcel was delivered at 1pm but it isn't on the doorstep."),
        g("16 15:40", "Megan Hart", "Front desk"),
        a("16 15:44", "Megan Hart", "phone", "Phone call: the courier's photo shows the porch; she looked while we were on the phone and found it behind the recycling box."),
        s("16 15:45", "solved"),
    ],
)

T(
    "Do you deliver to Belfast?",
    "Declan Murphy",
    ("delivery", "low", False, "a delivery question that arrived 25 minutes ago"),
    [
        c("18 10:05", "email", "Hi, do you deliver to Belfast, and is it the same price as the rest of the UK? Declan"),
        g("18 10:05", None, "Online orders"),
    ],
    as_of="18 10:30",
)

T(
    "Switch QC-31702 to next day?",
    "Usman Qureshi",
    ("delivery", "normal", False, "already on its way in time; answered within the hour"),
    [
        c("19 08:40", "email", "I ordered with standard delivery last night (QC-31702) but I need it by Saturday. Can I switch to next day? Usman"),
        g("19 09:20", "Jess Okoro", "Online orders"),
        a("19 09:25", "Jess Okoro", "email", "Hi Usman, it was dispatched first thing this morning and the courier shows it arriving tomorrow, Friday, so you'll have it before Saturday. No need to pay for next day. Jess"),
        s("19 09:25", "solved"),
    ],
)

T(
    "Quill Ridge not delivered",
    "Laura Kennedy",
    ("delivery", "high", True, "a lost bike; four contacts on three channels, four agents, and two days off work waiting in"),
    [
        c("10 18:30", "email", "Hi, my Quill Ridge (QC-31188) was due today and hasn't arrived. The tracking hasn't changed since Friday. Can you check? Laura Kennedy"),
        g("10 18:30", None, "Front desk"),
        g("11 09:30", "Megan Hart", None),
        a("11 09:40", "Megan Hart", "email", "Hi Laura, sorry it hasn't arrived. I've asked the courier for an update and will let you know as soon as I hear. Megan"),
        s("11 09:40", "pending"),
        c("12 19:15", "email", "Hi Megan, still nothing, and the tracking still says 'in transit' from last Friday. Has the courier come back to you? Laura"),
        s("12 19:15", "open"),
        c("14 11:20", "chat", "Hello, I'm chasing my bike order QC-31188 for the third time. It was due on Tuesday. Is anyone looking at this?"),
        g("14 11:21", "Sam Whitlock", None),
        a("14 11:24", "Sam Whitlock", "chat", "I'm sorry, Laura. I can see Megan asked the courier on Wednesday. I'm passing this to our online orders team to chase it urgently."),
        n("14 11:26", "Sam Whitlock", "Courier never replied to Megan. Can someone in online orders ring them first thing Monday?"),
        g("14 11:27", "Jess Okoro", "Online orders"),
        c("16 09:05", "phone", "Phone call: says she has taken two days off work waiting in for this bike and wants a refund if it can't be found today."),
        g("16 09:05", "Priya Nair", None),
        a("16 09:08", "Priya Nair", "phone", "Phone call: told her the courier has lost track of it and we'll send a replacement today or refund her, her choice. She'll ring back this afternoon."),
    ],
    as_of="16 09:20",
)

T(
    "Bike arrived without a front wheel",
    "Samuel Adeyemi",
    ("delivery", "normal", True, "asked for photos he'd already sent, the replacement wheel went to the wrong address, reopened, and no reply for a day and a half"),
    [
        c("14 16:20", "email", "My Quill Roam (QC-31540) arrived today without the front wheel. The box was sealed. Photos of the box, the label and the bike are attached. Samuel"),
        g("14 16:45", "Sam Whitlock", "Front desk"),
        a("14 16:50", "Sam Whitlock", "email", "Hi Samuel, sorry about that! Could you send photos of the box and the label so we can claim from the courier? Sam"),
        s("14 16:50", "pending"),
        c("15 09:10", "email", "I already sent photos in my first email, of the box, the label and the bike. Can you check? I just need the wheel so I can ride it. Samuel"),
        s("15 09:10", "open"),
        a("15 11:00", "Sam Whitlock", "email", "Sorry Samuel, you're right, I missed them. I've asked the workshop to send a front wheel out on Monday by next-day delivery. Sam"),
        s("15 11:00", "solved"),
        n("15 11:02", "Sam Whitlock", "Tom, can the workshop send a 700c front wheel for a Quill Roam to this customer on Monday, next day?"),
        g("15 11:03", "Tom Bell", "Workshop"),
        c("18 18:30", "email", "The wheel still hasn't arrived. Tracking says it was delivered to an address in Ashworth town centre, which isn't mine. I've now had a bike I can't ride for four days. Samuel"),
        s("18 18:30", "open"),
    ],
    as_of="20 09:00",
)

T(
    "Helmet arrived cracked",
    "Imogen Fairley",
    ("delivery", "normal", True, "three messages over four days about a helmet damaged in transit, and no reply at all"),
    [
        c("19 17:30", "web", "My helmet arrived today in a crushed box and the shell is cracked. I can't wear it like that. What do I do? Order QC-31655. Imogen"),
        g("19 17:30", None, "Front desk"),
        c("21 10:10", "email", "Hi, I sent a message through your website on Thursday about my cracked helmet and haven't heard back. Order QC-31655. Imogen"),
        c("23 19:40", "email", "Still no reply. That's my third message. I'd like a replacement or a refund. Imogen"),
    ],
    as_of="24 09:30",
)

T(
    "Our cargo bikes haven't arrived",
    "Yusuf Okonkwo",
    ("delivery", "high", True, "one email, but a business can't trade tomorrow without three bikes that are already a day late"),
    [
        c("20 08:10", "email", "Hi, our three Quill Haul cargo bikes (QC-31560) were due yesterday and haven't arrived. We're a local food delivery company and I've got riders booked from 11am tomorrow for the Saturday rush and nothing for them to ride. Can someone tell me today where they are? Yusuf Okonkwo, Larkspur Deliveries"),
        g("20 08:10", None, "Online orders"),
    ],
    as_of="20 12:40",
)

T(
    "WHERE IS MY PARCEL",
    "Zac Pullen",
    ("delivery", "low", False, "a furious first email about an order placed the day before; answered within two hours and the customer apologised"),
    [
        c("25 07:02", "email", "WHERE IS MY PARCEL. I ordered yesterday and it still hasn't come. This is the worst service I've ever had."),
        g("25 09:10", "Jess Okoro", "Online orders"),
        a("25 09:15", "Jess Okoro", "email", "Hi Zac, sorry for the worry. Your order QC-31802 went out by standard delivery, which takes 3 to 5 working days, so it should arrive by Monday at the latest. The tracking link is in your dispatch email. Jess"),
        s("25 09:15", "pending"),
        c("25 09:40", "email", "Ok, sorry, long week. Thanks for checking."),
        s("25 09:40", "open"),
        s("25 10:00", "solved"),
    ],
)

T(
    "Move bike delivery to Thursday",
    "Esther Obi",
    ("delivery", "low", False, "phoned, then emailed a follow-up; changed channel because it was easy, and both were answered within the hour"),
    [
        c("23 09:20", "phone", "Phone call: bike delivery for QC-31760 is booked for Wednesday; asked whether it can be Thursday instead as she's now working on Wednesday."),
        g("23 09:20", "Megan Hart", "Front desk"),
        a("23 09:24", "Megan Hart", "phone", "Phone call: moved the delivery to Thursday and told her she'll get a confirmation email."),
        c("23 09:50", "email", "Thanks for sorting that on the phone. Just to check, will Thursday be morning or afternoon? Esther"),
        a("23 10:30", "Megan Hart", "email", "Hi Esther, the courier delivers between 8am and 6pm and will text you a two-hour slot on Thursday morning. Megan"),
        s("23 10:30", "solved"),
    ],
)

T(
    "Parcel to Portree held at depot",
    "Rory McAllister",
    ("delivery", "normal", True, "an island delivery stuck for weeks; three emails, two promises, and the parcel still at the depot"),
    [
        c("18 10:00", "email", "Hi, I ordered a rack and panniers on 5 November (QC-31310) for delivery to Portree. Your site said 3 to 5 working days plus 2 for the islands, so it should have been here by Monday. Tracking says 'held at depot'. Rory McAllister"),
        g("18 11:30", "Jess Okoro", "Online orders"),
        a("18 11:40", "Jess Okoro", "email", "Hi Rory, sorry for the delay. I've asked the courier why it's being held and I'll update you. Jess"),
        s("18 11:40", "pending"),
        c("20 16:30", "email", "Any update? Still showing 'held at depot'. Rory"),
        s("20 16:30", "open"),
        a("23 10:15", "Jess Okoro", "email", "Hi Rory, the courier says the address label was damaged. They're relabelling it and it should reach you in 2 to 3 working days. Jess"),
        s("23 10:15", "pending"),
        c("26 19:05", "email", "It still hasn't arrived and the tracking still says 'held at depot'. That's three weeks since I ordered. I'd like it sent again or a refund. Rory"),
        s("26 19:05", "open"),
    ],
    as_of="27 09:00",
)

T(
    "Surprise birthday bike delivery",
    "Charlotte Nash",
    ("delivery", "low", False, "five emails over nine days, every one answered within hours; a delighted customer planning a surprise"),
    [
        c("16 20:15", "email", "Hi! I've just ordered a Quill Junior 24 (QC-31688) for my son's 9th birthday on Saturday the 28th. It's a surprise, so could it come while he's at school, before 3pm? Charlotte"),
        g("17 09:30", "Megan Hart", "Front desk"),
        a("17 09:40", "Megan Hart", "email", "Hi Charlotte, what a lovely present! I can ask the courier to come on a weekday before 3pm. Would Wednesday the 25th suit, so it's there in good time? Megan"),
        s("17 09:40", "pending"),
        c("17 10:05", "email", "Wednesday would be perfect, thank you!"),
        s("17 10:05", "open"),
        a("17 10:20", "Megan Hart", "email", "Done, it's booked for Wednesday the 25th. The courier will text you a two-hour slot that morning. Megan"),
        s("17 10:20", "pending"),
        c("17 21:30", "email", "Sorry, one more question! He's small for his age (130cm). Is the 24 right, or should I swap to the 20? Charlotte"),
        s("17 21:30", "open"),
        a("18 09:20", "Megan Hart", "email", "No need to be sorry! At 130cm the 24 is a good fit and the saddle goes low enough. He'll grow into it nicely. Megan"),
        s("18 09:20", "pending"),
        c("18 12:00", "email", "Brilliant. Last thing, promise: does it need assembling? I'm not very handy!"),
        s("18 12:00", "open"),
        a("18 12:15", "Megan Hart", "email", "It comes 90% assembled: you fit the handlebars, pedals and front wheel, which takes about 20 minutes with the tools in the box. If you'd rather, bring it in and we'll set it up for you. Megan"),
        s("18 12:15", "pending"),
        c("25 15:10", "email", "It's arrived and it's hidden in the shed! Thank you so much for all your help, Megan. Charlotte"),
        s("25 15:10", "open"),
        a("25 15:30", "Megan Hart", "email", "That's great to hear. Happy birthday to your son! Megan"),
        s("25 15:30", "solved"),
    ],
)
