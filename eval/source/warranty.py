from build import T, a, c, g, n, s

T(
    "Frame warranty on a Quill Ridge",
    "Hamza Butt",
    ("warranty", "low", False, "a policy question, answered within the hour"),
    [
        c("03 15:30", "web", "How long is the warranty on the frame of a Quill Ridge?"),
        g("03 16:10", "Callum Reid", "Warranty"),
        a("03 16:15", "Callum Reid", "web", "Hi Hamza, frames are covered for 2 years from the date of purchase against defects in materials and workmanship, and carbon frames for 5. The Quill Ridge is aluminium, so 2 years. Callum"),
        s("03 16:15", "solved"),
    ],
)

T(
    "Is a stretched chain covered?",
    "Georgia Platt",
    ("warranty", "low", False, "a policy question, answered within the hour"),
    [
        c("06 10:10", "email", "My chain is only 8 months old and it's already stretched. Is that covered by the warranty? Georgia"),
        g("06 11:00", "Callum Reid", "Warranty"),
        a("06 11:05", "Callum Reid", "email", "Hi Georgia, I'm afraid chains are normal wear items, like tyres and brake pads, so they aren't covered. How fast a chain wears depends a lot on the weather and cleaning. We can fit a new one while you wait. Callum"),
        s("06 11:05", "solved"),
    ],
)

T(
    "E-bike battery range has halved",
    "Martin Hale",
    ("warranty", "normal", False, "a battery question; told to bring it in, and the customer said he would"),
    [
        c("09 14:00", "email", "The battery on my Quill Tour (bought in March) now only gets me about half the range it used to. Is that a warranty issue? Martin"),
        g("09 15:00", "Callum Reid", "Warranty"),
        a("09 15:05", "Callum Reid", "email", "Hi Martin, e-bike batteries are covered for 1 year or 500 full charge cycles, whichever comes first, and a battery holding less than 70% of its original charge in that time is replaced. Bring the bike and your receipt in and we'll test it and tell you the outcome within 3 working days. Callum"),
        s("09 15:05", "pending"),
        c("09 15:30", "email", "Thanks, I'll bring it in on Saturday. Martin"),
        s("09 15:30", "open"),
        s("09 15:40", "solved"),
    ],
)

T(
    "Cracked frame after a crash",
    "Vikram Rao",
    ("warranty", "normal", False, "crash replacement explained in one reply"),
    [
        c("11 09:00", "email", "I came off my Quill Ridge on ice last week and the frame's cracked at the down tube. It's 18 months old. Is there anything you can do? Vikram"),
        g("11 10:15", "Callum Reid", "Warranty"),
        a("11 10:20", "Callum Reid", "email", "Hi Vikram, sorry to hear about the crash, I hope you're OK. Crash damage isn't covered by the warranty, but because the frame is within its 2-year period you can buy a replacement frame at 30% off. Bring it in and we'll check what else needs replacing. Callum"),
        s("11 10:20", "solved"),
    ],
)

T(
    "Do I need my receipt for a claim?",
    "Wendy Pike",
    ("warranty", "low", False, "answered on the call"),
    [
        c("12 11:30", "phone", "Phone call: wants to make a warranty claim on a wheel and asked whether she needs the receipt."),
        g("12 11:30", "Megan Hart", "Front desk"),
        a("12 11:33", "Megan Hart", "phone", "Phone call: yes, a receipt is needed for every claim; she bought it online, so the order email is fine. Told her to bring the bike and the email in."),
        s("12 11:34", "solved"),
    ],
)

T(
    "Rear hub warranty claim",
    "Xander Hollis",
    ("warranty", "normal", False, "a claim inspected and fixed inside the 3 working days promised"),
    [
        c("16 16:00", "email", "Hi, I dropped my bike off this morning for a warranty claim on the rear hub (clicking noise, bike bought in September). How will I know the outcome? Xander"),
        g("17 09:30", "Callum Reid", "Warranty"),
        a("17 09:35", "Callum Reid", "email", "Hi Xander, we'll inspect it within 3 working days and email you. Callum"),
        s("17 09:35", "pending"),
        a("18 14:00", "Callum Reid", "email", "Good news: the rear hub bearings were faulty, which is covered, as parts are covered for 90 days. We've replaced them free and the bike is ready to collect. Callum"),
        c("18 14:30", "email", "Great, thanks Callum!"),
        s("18 14:30", "open"),
        s("18 14:40", "solved"),
    ],
)

T(
    "Lost my receipt",
    "Yasmin Choudhury",
    ("warranty", "low", False, "a short chat; the order was found and the receipt resent"),
    [
        c("14 14:00", "chat", "Hi, I want to make a warranty claim but I've lost the receipt. I bought the bike online in May."),
        g("14 14:01", "Sam Whitlock", "Front desk"),
        a("14 14:02", "Sam Whitlock", "chat", "Hi Yasmin, no problem: for an online order your confirmation email counts as the receipt, or I can look it up. What's the email address on your account?"),
        c("14 14:04", "chat", "It's yasmin.c@example.com"),
        a("14 14:06", "Sam Whitlock", "chat", "Found it, QC-28833. I've emailed you a copy. Bring the bike in with that and we'll inspect it within 3 working days."),
        c("14 14:07", "chat", "Brilliant, thank you!"),
        s("14 14:10", "solved"),
    ],
)

T(
    "Buckled wheel in a race",
    "Zoe Hartley",
    ("warranty", "low", False, "not covered, explained in one reply"),
    [
        c("23 10:30", "email", "I buckled my rear wheel in a cyclocross race on Sunday. It's 2 months old. Is it covered by the warranty? Zoe"),
        g("23 11:15", "Callum Reid", "Warranty"),
        a("23 11:20", "Callum Reid", "email", "Hi Zoe, I'm sorry, damage from racing isn't covered. We can true or rebuild the wheel in the workshop; bring it in and we'll give you a price. Callum"),
        s("23 11:20", "solved"),
    ],
)

T(
    "Crack in my carbon frame",
    "Isla Fraser",
    ("warranty", "normal", True, "a carbon frame claim taking two weeks; reopened, asked three times on two channels, passed through three teams"),
    [
        c("02 10:00", "email", "Hi, I've found a crack near the bottom bracket of my Quill Aero carbon frame. I bought it from you in 2023, so it should be within the 5-year carbon warranty. What do I need to do? Isla Fraser"),
        g("02 11:00", "Megan Hart", "Front desk"),
        a("02 11:05", "Megan Hart", "email", "Hi Isla, bring the bike and your receipt in and our warranty team will inspect it within 3 working days. Megan"),
        s("02 11:05", "solved"),
        c("09 17:20", "email", "I dropped the bike off last Tuesday with my receipt. That's 4 working days and I've heard nothing. Has anyone looked at it? Isla"),
        s("09 17:20", "open"),
        g("10 09:30", "Callum Reid", "Warranty"),
        a("10 09:40", "Callum Reid", "email", "Hi Isla, sorry, it's with me now and I'll inspect it today. Callum"),
        n("10 16:00", "Callum Reid", "Crack confirmed, looks like a manufacturing defect. Tom, can you check the BB shell before I send photos to the frame supplier?"),
        g("10 16:01", "Tom Bell", "Workshop"),
        c("13 12:00", "chat", "Hi, I'm waiting on a warranty decision on my carbon frame. Callum said he'd inspect it on Tuesday. Is there any news?"),
        g("13 12:04", "Megan Hart", "Front desk"),
        a("13 12:06", "Megan Hart", "chat", "Sorry Isla, I can see the frame has been inspected and it's with the workshop. I'll ask Callum to email you today."),
        c("17 18:10", "email", "Still no email from Callum. I've now asked three times. It's been two weeks since I brought the bike in and I've no idea whether you're replacing the frame. Isla"),
    ],
    as_of="18 10:00",
)

T(
    "E-bike motor cut out",
    "Ethan Ward",
    ("warranty", "normal", True, "an e-bike motor away for three weeks; five contacts, a missed call back, and two days without a reply"),
    [
        c("02 13:00", "email", "Hi, my Quill Tour's motor cut out completely on Saturday. It's 7 months old. I use it to get to work every day. Ethan"),
        g("02 14:00", "Callum Reid", "Warranty"),
        a("02 14:10", "Callum Reid", "email", "Hi Ethan, sorry to hear that. Bring it in and we'll test it; if it's the motor, we send it to the manufacturer under warranty. Callum"),
        s("02 14:10", "pending"),
        c("03 08:30", "email", "Dropping it in this morning. Ethan"),
        s("03 08:30", "open"),
        a("04 15:00", "Callum Reid", "email", "Hi Ethan, the motor has failed. I've sent it to the manufacturer under warranty; they usually take about two weeks. I'll keep you posted. Callum"),
        s("04 15:00", "hold"),
        c("16 12:30", "email", "Hi Callum, it's been two weeks. Any word from the manufacturer? Ethan"),
        s("16 12:30", "open"),
        a("16 16:00", "Callum Reid", "email", "Hi Ethan, they've received it and say another week. Sorry. Callum"),
        s("16 16:00", "hold"),
        c("23 17:45", "phone", "Phone call: another week has gone by with no news. He has been paying for the bus for three weeks and, as he said in his first email, uses the bike to get to work every day. Asked for a loan bike or a date."),
        s("23 17:45", "open"),
        g("23 17:45", "Megan Hart", "Front desk"),
        a("23 17:50", "Megan Hart", "phone", "Phone call: said I'd ask Callum about a loan bike and get back to him tomorrow."),
        c("24 18:20", "email", "No call back today. Can someone please just give me a date? Ethan"),
    ],
    as_of="26 09:00",
)

T(
    "Replacement battery doing the same thing",
    "Ruby Clarke",
    ("warranty", "normal", True, "a warranty replacement that didn't fix it; reopened, and the new agent asked her to explain it all again"),
    [
        c("05 10:00", "email", "Hi, my Quill Tour battery (10 months old) drops from 60% to nothing in a few minutes. Ruby"),
        g("05 11:00", "Callum Reid", "Warranty"),
        a("05 11:10", "Callum Reid", "email", "Hi Ruby, that sounds like a battery fault, which is covered in the first year. Bring it in with your receipt and we'll test it. Callum"),
        s("05 11:10", "pending"),
        n("09 14:00", "Callum Reid", "Battery at 52% capacity, under 70%: replacing under warranty."),
        a("09 14:10", "Callum Reid", "email", "Hi Ruby, the battery tested at 52% of its original capacity, so we've replaced it under warranty. The bike is ready to collect. Callum"),
        s("09 14:10", "solved"),
        c("20 08:45", "email", "Hi Callum, the new battery is doing exactly the same thing: 60% then nothing, two minutes from home this morning. I think it might be the bike, not the battery. Ruby"),
        s("20 08:45", "open"),
        g("20 09:30", "Owen Price", "Workshop"),
        a("20 09:40", "Owen Price", "email", "Hi Ruby, sorry to hear that. Could you tell me what's happening and how old the bike is? Owen"),
        s("20 09:40", "pending"),
        c("20 10:15", "email", "It's all in my emails to Callum. The bike is 10 months old and the battery drops from 60% to nothing, just like before the replacement. Can you read the ticket please? I've explained this twice now. Ruby"),
        s("20 10:15", "open"),
    ],
    as_of="20 15:00",
)

T(
    "Cargo bike frame cracked: we deliver on it",
    "Bronwen Jenkins",
    ("warranty", "high", True, "two contacts in a morning, but a bakery's delivery bike is out of action and the usual 3-day inspection means three more days of rounds by car"),
    [
        c("25 06:40", "email", "Hi, the frame on our Quill Haul cargo bike has cracked at the weld behind the box. We bought it from you in April. We deliver bread to 14 cafés every morning on it, and today I've had to do the round in my car. Can you look at it today or tomorrow? Bronwen Jenkins, Hollin Bakery"),
        g("25 06:40", None, "Front desk"),
        c("25 09:20", "phone", "Phone call: rang about her email this morning; the bakery's cargo bike frame has cracked and they can't do their deliveries on it. Wants to know when someone can look at it."),
        g("25 09:20", "Megan Hart", None),
        a("25 09:24", "Megan Hart", "phone", "Phone call: told her to bring it in and the warranty team will inspect it within 3 working days."),
        s("25 09:24", "open"),
    ],
    as_of="25 09:40",
)

T(
    "Your warranty is worthless",
    "Jamal Barker",
    ("warranty", "low", False, "angry about a policy, answered properly the next morning; no real effort"),
    [
        c("10 20:30", "email", "Your 'warranty' is worthless. My tyres are worn out after 4 months and you won't replace them? What exactly does it cover then? Never buying from you again."),
        g("11 09:30", "Callum Reid", "Warranty"),
        a("11 09:40", "Callum Reid", "email", "Hi Jamal, sorry for the frustration. Tyres are normal wear items, like chains and brake pads, so they aren't covered. The warranty covers defects: frames for 2 years (carbon for 5), parts and components for 90 days, and e-bike batteries for 1 year. If you like, we can check the tyre pressures and wheel alignment next time you're in, as fast wear can have a cause. Callum"),
        s("11 09:40", "pending"),
        c("11 12:00", "email", "Fine. Still think it's a con."),
        s("11 12:00", "open"),
        s("11 12:30", "solved"),
    ],
)

T(
    "Front derailleur warranty claim",
    "Lucy Pembroke",
    ("warranty", "normal", False, "handled between warranty and the workshop behind the scenes; the customer wrote once and had the outcome the next day"),
    [
        c("19 11:00", "email", "Hi, I've left my bike with you for a warranty claim on the front derailleur, which stopped shifting after 6 weeks. When will I hear? Lucy"),
        g("19 11:30", "Callum Reid", "Warranty"),
        a("19 11:35", "Callum Reid", "email", "Hi Lucy, we'll inspect it within 3 working days and email you the outcome. Callum"),
        s("19 11:35", "pending"),
        n("19 15:00", "Callum Reid", "Tom, can you check the derailleur? Looks like a bent cage."),
        g("19 15:01", "Tom Bell", "Workshop"),
        n("20 16:00", "Tom Bell", "Derailleur cage defect, covered. Replaced."),
        g("20 16:02", "Callum Reid", "Warranty"),
        a("20 16:10", "Callum Reid", "email", "Hi Lucy, the derailleur had a manufacturing defect, so we've replaced it under warranty at no cost. It's ready to collect. Callum"),
        s("20 16:10", "solved"),
    ],
)

T(
    "Rust on a 6-month-old frame",
    "Carys Llewellyn",
    ("warranty", "normal", True, "asked for photos she'd already sent, sent them on three channels, and no reply for two and a half days"),
    [
        c("15 14:00", "web", "Hi, there's rust coming through the paint on my Quill Roam frame, around the bottle cage bolts. It's 6 months old. Photos attached. Is this covered? Carys"),
        g("16 10:00", "Callum Reid", "Warranty"),
        a("16 10:10", "Callum Reid", "web", "Hi Carys, could you send some photos of the rust? Callum"),
        s("16 10:10", "pending"),
        c("16 12:30", "chat", "Hi, Callum asked me for photos but I attached them to my web form yesterday. Can you see them?"),
        s("16 12:30", "open"),
        g("16 12:31", "Megan Hart", "Front desk"),
        a("16 12:33", "Megan Hart", "chat", "I can't see attachments from here, sorry. Could you email them to the warranty team?"),
        c("16 19:00", "email", "Attached again: the photos of the rust I sent yesterday on the website form. Carys"),
    ],
    as_of="19 09:30",
)

T(
    "Warranty claim",
    None,
    ("warranty", "normal", None, "opened during a phone call with no note of what was said: no history to judge"),
    [
        g("26 15:10", "Callum Reid", "Warranty"),
    ],
    as_of="26 15:30",
)
