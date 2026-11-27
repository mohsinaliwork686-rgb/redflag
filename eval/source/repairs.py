from build import T, a, c, g, n, s

T(
    "How much is a basic service?",
    "Lewis Abbott",
    ("repairs", "low", False, "a price question, answered in half an hour"),
    [
        c("02 11:15", "web", "How much is a basic service and what does it include?"),
        g("02 11:40", "Megan Hart", "Front desk"),
        a("02 11:45", "Megan Hart", "web", "Hi Lewis, a basic service is £45: gears and brakes adjusted, the chain cleaned and oiled, and a safety check. Parts are extra, and we always ask before fitting anything over £20. Megan"),
        s("02 11:45", "solved"),
    ],
)

T(
    "Book a full service",
    "Maya Singh",
    ("repairs", "low", False, "a booking, made the same morning"),
    [
        c("03 08:15", "email", "Hi, could I book my road bike in for a full service next week? Any day is fine. Maya"),
        g("03 09:30", "Tom Bell", "Workshop"),
        a("03 09:35", "Tom Bell", "email", "Hi Maya, I've booked you in for a full service (£95) on Tuesday 10 November. Drop it off any time from 9am; it's usually ready within 3 working days. Tom"),
        s("03 09:35", "solved"),
    ],
)

T(
    "Puncture repair while I wait?",
    "Felix Warren",
    ("repairs", "low", False, "answered on the call"),
    [
        c("07 09:40", "phone", "Phone call: asked if we can fix a puncture while he waits this morning."),
        g("07 09:40", "Sam Whitlock", "Front desk"),
        a("07 09:42", "Sam Whitlock", "phone", "Phone call: yes, £12 and usually done within 20 minutes; told him to come in any time before 6."),
        s("07 09:43", "solved"),
    ],
)

T(
    "Is my bike ready?",
    "Gemma Royle",
    ("repairs", "low", False, "answered on the call"),
    [
        c("05 14:20", "phone", "Phone call: asked whether her bike, in for a basic service since Monday, is ready."),
        g("05 14:20", "Owen Price", "Workshop"),
        a("05 14:23", "Owen Price", "phone", "Phone call: checked, it's finished; told her she can collect any time before 6pm."),
        s("05 14:24", "solved"),
    ],
)

T(
    "Do you service e-bikes?",
    "Ivy Chen",
    ("repairs", "low", False, "a short chat, answered in minutes"),
    [
        c("04 15:00", "chat", "Hi, do you service e-bikes? I didn't buy mine from you."),
        g("04 15:01", "Megan Hart", "Front desk"),
        a("04 15:02", "Megan Hart", "chat", "Hi Ivy, we service e-bikes from the brands we sell. Which one is yours?"),
        c("04 15:03", "chat", "It's a Quill Tour, bought secondhand."),
        a("04 15:04", "Megan Hart", "chat", "Then yes, we can service it. We don't repair motors or batteries ourselves, but we can send them to the manufacturer. You can book online."),
        c("04 15:05", "chat", "Great, thanks!"),
        s("04 15:10", "solved"),
    ],
)

T(
    "Chain and cassette worn: OK to replace?",
    "Jack Whitaker",
    ("repairs", "low", False, "the workshop asked before fitting parts over £20 and the customer said yes"),
    [
        g("09 11:20", "Tom Bell", "Workshop"),
        a("09 11:20", "Tom Bell", "email", "Hi Jack, your bike is in for a basic service. The chain and cassette are worn and skipping under load. Replacing both would be £58 in parts on top of the £45 service. Shall we go ahead? Tom"),
        s("09 11:20", "pending"),
        c("09 12:05", "email", "Yes please, go ahead. Thanks for checking. Jack"),
        s("09 12:05", "open"),
        a("09 12:15", "Tom Bell", "email", "Thanks Jack, it'll be ready tomorrow afternoon. Tom"),
        s("09 12:15", "solved"),
    ],
)

T(
    "How long does a service take?",
    "Kofi Mensah",
    ("repairs", "low", False, "one question, answered within the hour"),
    [
        c("11 13:00", "email", "How long does a basic service take at the moment? I need my bike back for the weekend. Kofi"),
        g("11 13:40", "Owen Price", "Workshop"),
        a("11 13:45", "Owen Price", "email", "Hi Kofi, we usually finish within 3 working days. If you drop it off tomorrow morning it'll be ready by Saturday afternoon at the latest. Owen"),
        s("11 13:45", "solved"),
    ],
)

T(
    "Can you fit mudguards?",
    "Thea Morris",
    ("repairs", "low", False, "one question sent on a Friday evening, not yet answered before opening"),
    [
        c("13 17:30", "web", "Can you fit mudguards to a Quill Roam? It has the mounts. Thea"),
        g("13 17:30", None, "Front desk"),
    ],
    as_of="14 08:45",
)

T(
    "Booking my free safety check",
    "Neil Corrigan",
    ("repairs", "low", False, "a membership question, answered in half an hour"),
    [
        c("16 10:00", "email", "I joined the Quillbrook Club in the summer. How do I book my free safety check? Neil"),
        g("16 10:30", "Megan Hart", "Front desk"),
        a("16 10:34", "Megan Hart", "email", "Hi Neil, book it online like a normal service and choose 'Club safety check'; it's free once a year. Or just drop in. Megan"),
        s("16 10:34", "solved"),
    ],
)

T(
    "Collecting my bike on Sunday",
    "Olivia Brandt",
    ("repairs", "low", False, "one question, answered in 25 minutes"),
    [
        c("21 15:00", "web", "My bike's in for a service and should be ready today, but I can't get there until tomorrow. Are you open on Sunday? Olivia"),
        g("21 15:20", "Sam Whitlock", "Front desk"),
        a("21 15:25", "Sam Whitlock", "web", "Hi Olivia, yes, we're open 10am to 4pm on Sundays, and your bike is ready. See you tomorrow! Sam"),
        s("21 15:25", "solved"),
    ],
)

T(
    "Gears slipping after full service",
    "Dominic Reeve",
    ("repairs", "normal", True, "gears still slipping after a paid service; reopened twice, three visits, three people, and a refund demand"),
    [
        c("02 17:00", "email", "Hi, I collected my bike after a full service on Saturday (£95) and the gears are slipping on the climb to work, worse than before. Can you have another look? Dominic"),
        g("03 09:20", "Tom Bell", "Workshop"),
        a("03 09:25", "Tom Bell", "email", "Hi Dominic, sorry to hear that. Bring it in whenever suits and we'll adjust it. Tom"),
        s("03 09:25", "pending"),
        c("03 09:40", "email", "I'll drop it in tomorrow at 9. Dominic"),
        s("03 09:40", "open"),
        a("04 11:00", "Tom Bell", "email", "Hi Dominic, all adjusted: the rear derailleur hanger was slightly bent. It's ready to collect. Tom"),
        s("04 11:00", "solved"),
        c("09 09:10", "phone", "Phone call: the gears are slipping again, same as before. Annoyed: he paid £95 and has had to come in twice already. Asked for someone else to look at it."),
        s("09 09:10", "open"),
        g("09 09:10", "Owen Price", None),
        a("09 09:15", "Owen Price", "phone", "Phone call: apologised and asked him to bring it in tomorrow; I'll check the cable and hanger myself."),
        n("10 15:00", "Owen Price", "Replaced gear cable and outer, realigned hanger. Test ridden, no slipping."),
        a("10 15:10", "Owen Price", "email", "Hi Dominic, I've replaced the gear cable and outer and realigned the hanger, at no charge. I've test ridden it on the hill behind the shop and it's shifting cleanly. Owen"),
        s("10 15:10", "solved"),
        c("12 18:45", "web", "It's slipping again. This is the third time. I need this bike to get to work. I want a refund for the service or a proper fix. Dominic Reeve"),
        s("12 18:45", "open"),
        g("13 09:05", "Megan Hart", "Front desk"),
    ],
    as_of="13 09:10",
)

T(
    "Is my bike ready? (in since 2 November)",
    "Bethany Cole",
    ("repairs", "normal", True, "a 3-day service now three weeks; ignored twice, a promised call that never came, and passed back and forth"),
    [
        c("06 16:00", "email", "Hi, I dropped my bike off for a basic service on Monday and was told 3 working days. Is it ready? Bethany"),
        g("07 10:30", "Owen Price", "Workshop"),
        a("07 10:35", "Owen Price", "email", "Hi Bethany, the rear brake caliper needs replacing and we're waiting for the part, which should be here early next week. Sorry for the delay. Owen"),
        s("07 10:35", "hold"),
        c("12 12:00", "email", "Hi Owen, any news on the brake part? It's been 10 days now. Bethany"),
        s("12 12:00", "open"),
        c("16 17:30", "email", "Still nothing on my bike. Nobody has replied to my last email. I've been borrowing my sister's bike for two weeks. Bethany"),
        g("17 09:40", "Megan Hart", "Front desk"),
        n("17 09:42", "Megan Hart", "Customer hasn't had a reply since 7 Nov. Owen, where's the caliper?"),
        a("17 09:45", "Megan Hart", "email", "Hi Bethany, I'm very sorry nobody replied. I've asked the workshop for an update and I'll call you today. Megan"),
        s("17 09:45", "hold"),
        g("17 09:50", "Owen Price", "Workshop"),
        c("23 10:20", "phone", "Phone call: no call came last Tuesday as promised, and the bike has now been in for three weeks. Wants it back today, fixed or not."),
        s("23 10:20", "open"),
        g("23 10:20", "Tom Bell", None),
        a("23 10:25", "Tom Bell", "phone", "Phone call: the caliper is still on back order. Offered to fit a different caliper today at no extra cost; she agreed and will collect at 5."),
    ],
    as_of="23 10:40",
)

T(
    "Charged £140 for a £45 service",
    "Adam Firth",
    ("repairs", "normal", True, "parts fitted without asking; wrote three times, passed through three teams, reopened after a partial refund"),
    [
        c("14 17:10", "email", "I was charged £140 today for what was booked as a £45 basic service. Nobody asked me before fitting new tyres and a chain. Your own website says you ask before fitting parts over £20. I want the difference back. Adam Firth"),
        g("14 17:30", "Sam Whitlock", "Front desk"),
        a("14 17:40", "Sam Whitlock", "email", "Hi Adam, I'm sorry, you're right that we should have asked. I've passed this to the workshop to look at on Monday. Sam"),
        s("14 17:40", "open"),
        n("14 17:42", "Sam Whitlock", "Tom: tyres and chain fitted on this bike without approval, £95 over the quote. Can you review?"),
        g("14 17:43", "Tom Bell", "Workshop"),
        c("17 08:30", "email", "I haven't heard anything since Saturday. Can you confirm the refund? Adam"),
        a("17 11:00", "Tom Bell", "email", "Hi Adam, the tyres were worn through to the casing and the chain was badly stretched, which is why they were replaced, but we should have called you first. We'll refund £50 as a goodwill gesture. Tom"),
        s("17 11:00", "solved"),
        c("17 11:45", "email", "£50? I didn't agree to any of it. Either refund the £95 of parts I didn't approve, or I'll bring the old parts back and you can refit them. I've had to write three times now. Adam"),
        s("17 11:45", "open"),
        g("17 12:00", "Lena Brooks", "Returns"),
    ],
    as_of="18 10:00",
)

T(
    "My e-bike is my work transport",
    "Holly Tran",
    ("repairs", "high", True, "one call, but a community nurse has 11 patient visits tomorrow and no bike"),
    [
        c("18 16:40", "phone", "Phone call: community nurse who does her home visits on her Quill Tour e-bike. Dropped it off on Monday for a basic service, was told 3 working days, and has just been told it'll be next week because of a part. She has 11 patient visits tomorrow and no other transport. Asked if anything can be done today."),
        g("18 16:40", "Megan Hart", "Front desk"),
        a("18 16:43", "Megan Hart", "phone", "Phone call: said I'd speak to the workshop and ring her back before we close."),
        s("18 16:43", "open"),
    ],
    as_of="18 17:00",
)

T(
    "Handbuilt gravel wheelset",
    "Freya Lindqvist",
    ("repairs", "low", False, "five emails speccing a custom wheel build; every one answered the same day and the customer is excited"),
    [
        c("16 19:00", "email", "Hi! I'd love a handbuilt wheelset for my gravel bike. I'm thinking 32 spokes, a wide aluminium rim and a hub that's easy to service. Budget around £450. Is that something you do? Freya"),
        g("17 10:00", "Tom Bell", "Workshop"),
        a("17 10:10", "Tom Bell", "email", "Hi Freya, yes, we build wheels in the workshop and that's a sensible spec. For a gravel bike I'd go 32 spokes front and rear with a 25mm internal rim. Do you want them tubeless? Tom"),
        s("17 10:10", "pending"),
        c("17 12:30", "email", "Yes, tubeless please! And could the rear hub have a quieter freehub? My old one is very loud on group rides."),
        s("17 12:30", "open"),
        a("17 14:00", "Tom Bell", "email", "Easily done. I'd suggest a hub with a 36-tooth ratchet, which is fairly quiet. That comes to £440 with tubeless tape and valves. Tom"),
        s("17 14:00", "pending"),
        c("17 18:20", "email", "Perfect. What colour spoke nipples can you do? I'm being fussy now!"),
        s("17 18:20", "open"),
        a("18 09:30", "Tom Bell", "email", "Not fussy at all! Black, silver or red. Tom"),
        s("18 09:30", "pending"),
        c("18 10:15", "email", "Red please! How long does a build take?"),
        s("18 10:15", "open"),
        a("18 11:00", "Tom Bell", "email", "About a week. I'll email you when they're ready. Wheels built to order can't be returned, so have a think and confirm when you're happy. Tom"),
        s("18 11:00", "pending"),
        c("18 20:00", "email", "Totally happy, please go ahead. Can't wait! Freya"),
        s("18 20:00", "open"),
        a("19 09:15", "Tom Bell", "email", "Brilliant, I've ordered the parts today. Tom"),
        s("19 09:15", "pending"),
    ],
    as_of="19 09:20",
)

T(
    "Move my service to next week",
    "Caleb Morgan",
    ("repairs", "low", False, "passed from the front desk to the workshop, but the customer had one answer within the hour"),
    [
        c("24 09:05", "email", "Hi, my service is booked for tomorrow but I've got a work trip. Can I move it to next Tuesday? Caleb Morgan"),
        g("24 09:05", None, "Front desk"),
        g("24 09:20", "Megan Hart", None),
        n("24 09:22", "Megan Hart", "Passing to the workshop to rebook."),
        g("24 09:23", "Owen Price", "Workshop"),
        a("24 09:50", "Owen Price", "email", "Hi Caleb, no problem, I've moved your service to Tuesday 1 December. Owen"),
        s("24 09:50", "solved"),
    ],
)

T(
    "Front brake squealing after new pads",
    "Victoria Ames",
    ("repairs", "normal", True, "brake still squealing after a service; reopened, brought back twice, and nobody could say what was done"),
    [
        c("05 12:40", "chat", "Hi, you replaced my brake pads on Tuesday and now the front brake squeals really loudly. Is that normal?"),
        g("05 12:41", "Megan Hart", "Front desk"),
        a("05 12:43", "Megan Hart", "chat", "Hi Victoria, new pads can squeal for the first few rides while they bed in. Try a few firm stops on a quiet road; if it's still noisy after a week, bring it back in."),
        c("05 12:44", "chat", "Ok, will try that."),
        s("05 12:50", "solved"),
        c("13 18:20", "email", "Hi, I've done the firm stops all week and the front brake still squeals, loud enough that people turn round. Can someone look at it? Victoria"),
        s("13 18:20", "open"),
        g("14 10:00", "Tom Bell", "Workshop"),
        a("14 10:10", "Tom Bell", "email", "Hi Victoria, sorry about that. Bring it in on Monday and I'll clean the rotor and check the pads. Tom"),
        s("14 10:10", "pending"),
        c("16 17:50", "email", "I dropped it in this morning as you said, but when I collected it at 5 the brake still squeals and nobody could tell me what had been done. That's the second time I've had to bring it in. Victoria"),
        s("16 17:50", "open"),
    ],
    as_of="17 11:00",
)

T(
    "Headset bearing price",
    "Paul Stavros",
    ("repairs", "low", False, "one question, unanswered over the weekend but not chased; slow, not yet high effort"),
    [
        c("21 17:50", "email", "Hi, could you give me a rough price to replace the headset bearings on a 2019 Quill Ridge? It creaks when I turn. Paul"),
        g("21 17:50", None, "Workshop"),
    ],
    as_of="23 08:30",
)
