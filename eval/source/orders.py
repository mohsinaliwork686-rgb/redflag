from build import T, a, c, g, n, s

T(
    "Do you have the Quill Roam in a medium?",
    "Aisha Rahman",
    ("orders", "low", False, "a stock question, answered within the hour"),
    [
        c("03 10:12", "web", "Hi, do you have the Quill Roam hybrid in a medium frame in stock? I'd like to come and try one on Saturday. Thanks, Aisha"),
        g("03 11:02", "Megan Hart", "Front desk"),
        a("03 11:05", "Megan Hart", "web", "Hi Aisha, yes, we have two Quill Roams in medium in the shop at the moment. You're welcome to test ride one on Saturday: bring a photo ID, and it's worth booking ahead at weekends. Reply with a time and I'll put one aside for you. Megan"),
        s("03 11:05", "solved"),
    ],
)

T(
    "Change of delivery address for QC-31408",
    "Ben Carter",
    ("orders", "normal", False, "address change before dispatch, done the next morning"),
    [
        c("04 19:40", "email", "Hello, I ordered a track pump and two inner tubes this afternoon (QC-31408) and realised it's going to my old flat. Could you send it to 22 Hawthorn Road, Ashworth instead? Thanks, Ben"),
        g("05 09:20", "Jess Okoro", "Online orders"),
        a("05 09:24", "Jess Okoro", "email", "Hi Ben, no problem. QC-31408 hadn't been packed yet, so I've changed the delivery address to 22 Hawthorn Road. It should go out today and arrive in 3 to 5 working days. Jess"),
        s("05 09:24", "solved"),
    ],
)

T(
    "No order confirmation",
    "Chloe Bennett",
    ("orders", "normal", False, "one question sent on a Sunday night, not yet answered before opening"),
    [
        c("08 21:15", "email", "I placed an order last night for a helmet and lights but never got a confirmation email. Money has left my account. Can you check it went through? Chloe Bennett"),
        g("08 21:15", None, "Online orders"),
    ],
    as_of="09 08:30",
)

T(
    "Add a bottle cage to my order",
    "Daniel Hughes",
    ("orders", "low", False, "quick chat, answered in two minutes"),
    [
        c("12 13:02", "chat", "Hi, I just ordered a saddle bag, can I add a bottle cage to the same order?"),
        g("12 13:03", "Jess Okoro", "Online orders"),
        a("12 13:04", "Jess Okoro", "chat", "Hi Daniel, I can't add items to an order once it's placed, but if you order the cage before 2pm today I'll make sure they're packed together and you'll only see one parcel."),
        c("12 13:06", "chat", "Perfect, ordering now. Thanks!"),
        a("12 13:07", "Jess Okoro", "chat", "Great, I'll keep an eye out for it."),
        s("12 13:20", "solved"),
    ],
)

T(
    "Black Friday helmet price in the shop?",
    "Fatima Malik",
    ("orders", "low", False, "a price question, answered within the hour"),
    [
        c("26 08:30", "email", "Is the Black Friday price on the commuter helmets online only, or can I get it in the shop tomorrow? I'd rather try one on. Fatima"),
        g("26 09:40", "Megan Hart", "Front desk"),
        a("26 09:45", "Megan Hart", "email", "Hi Fatima, the sale prices are the same in the shop and online, so you can try them on tomorrow. We open at 9am. Megan"),
        s("26 09:45", "solved"),
    ],
)

T(
    "Please cancel QC-31620",
    "Liam O'Connor",
    ("orders", "normal", False, "cancelled within 20 minutes"),
    [
        c("17 16:45", "email", "Hi, I've just ordered the wrong size inner tubes (700x25 instead of 700x32). Could you cancel QC-31620 and I'll reorder? Thanks, Liam"),
        g("17 16:58", "Jess Okoro", "Online orders"),
        a("17 17:02", "Jess Okoro", "email", "Hi Liam, done: QC-31620 is cancelled before it was packed, and the £16.95 goes back to your card within 5 working days. Jess"),
        s("17 17:02", "solved"),
    ],
)

T(
    "Tyres in stock for today?",
    "Hannah Lewis",
    ("orders", "low", False, "a stock question by phone, answered on the call"),
    [
        c("21 10:15", "phone", "Phone call: asked whether we have 700x32 puncture-resistant tyres in stock, to collect this afternoon."),
        g("21 10:15", "Sam Whitlock", "Front desk"),
        a("21 10:17", "Sam Whitlock", "phone", "Phone call: told her we have four in stock and put two aside at the counter under her name until 6pm."),
        s("21 10:18", "solved"),
    ],
)

T(
    "Do you price match?",
    "Oliver Grant",
    ("orders", "low", False, "a policy question, answered the same day"),
    [
        c("09 12:30", "web", "Hi, the folding lock you sell for £60 is £52 elsewhere online. Do you price match? Oliver"),
        g("09 14:05", "Megan Hart", "Front desk"),
        a("09 14:10", "Megan Hart", "web", "Hi Oliver, we don't price match, sorry. If you're a Quillbrook Club member you'd get 10% off locks and other accessories, which brings it to £54. Megan"),
        s("09 14:10", "solved"),
    ],
)

T(
    "Bulk order of inner tubes for our club",
    "Grace Evans",
    ("orders", "low", False, "a club order set up in two replies"),
    [
        c("11 18:20", "email", "Hi, I run the Ashworth Wheelers Sunday rides. We'd like about 40 inner tubes (mostly 700x28) for our spares kit. Is there any discount for a club order? Grace"),
        g("12 09:30", "Jess Okoro", "Online orders"),
        a("12 09:35", "Jess Okoro", "email", "Hi Grace, happy to help. For an order that size we can do 10% off. Send me the exact sizes and I'll get them ready for click and collect. Jess"),
        s("12 09:35", "pending"),
        c("12 20:10", "email", "Brilliant, thank you. 30 x 700x28 and 10 x 700x32 please. Grace"),
        s("12 20:10", "open"),
        a("13 09:20", "Jess Okoro", "email", "Thanks Grace, that's set up as QC-31571 and will be ready to collect on Monday. Jess"),
        s("13 09:20", "solved"),
    ],
)

T(
    "VAT invoice for QC-31377",
    "Marcus Webb",
    ("orders", "low", False, "an invoice request, sent within the hour"),
    [
        c("16 11:00", "email", "Hello, I bought a cargo trailer for my business (QC-31377). Could you send a VAT invoice addressed to Webb Joinery Ltd? Marcus Webb"),
        g("16 11:40", "Priya Nair", "Online orders"),
        a("16 11:52", "Priya Nair", "email", "Hi Marcus, the VAT invoice for QC-31377, addressed to Webb Joinery Ltd, is attached. Priya"),
        s("16 11:52", "solved"),
    ],
)

T(
    "Order paid but showing cancelled",
    "Natalie Shaw",
    ("orders", "high", True, "£649 taken for a bike order marked cancelled; chased, phoned, and passed between three people"),
    [
        c("09 20:05", "email", "Hi, I ordered a Quill Roam on Saturday (QC-31502) and paid £649. Today my account says the order is cancelled, but the money has gone from my bank. Can you tell me what's happening? Natalie Shaw"),
        g("09 20:05", None, "Front desk"),
        g("10 09:45", "Megan Hart", "Front desk"),
        a("10 09:50", "Megan Hart", "email", "Hi Natalie, sorry about this. I can see the order but not why it was cancelled, so I've passed it to our online orders team, who'll be in touch today. Megan"),
        s("10 09:50", "open"),
        n("10 09:52", "Megan Hart", "Payment taken but the order shows cancelled. Jess, can you check with the payment provider?"),
        g("10 09:53", "Jess Okoro", "Online orders"),
        c("11 19:30", "email", "Hi, I haven't heard anything since yesterday morning. The money is still gone and the order still says cancelled. Please can someone look at this. Natalie"),
        a("12 10:15", "Jess Okoro", "email", "Hi Natalie, the payment provider's fraud check cancelled the order after the payment was taken. They'll release the £649 within 5 working days, or we can re-place the order now if you'd like to pay again. Jess"),
        s("12 10:15", "pending"),
        c("12 12:40", "phone", "Phone call: upset that she would have to pay £649 a second time to get the bike, and that she was told on Tuesday someone would be in touch the same day and had to chase. Wants the original payment used, not a second one."),
        s("12 12:40", "open"),
        g("12 12:40", "Priya Nair", None),
        a("12 12:45", "Priya Nair", "phone", "Phone call: told her I'd speak to the payment provider today and ring her back by 4pm."),
    ],
    as_of="12 13:00",
)

T(
    "Order QC-31290 still processing",
    "Kieran Doyle",
    ("orders", "normal", True, "a week stuck in processing; emailed twice, then chat, three agents and no straight answer"),
    [
        c("09 08:50", "email", "Hi, I ordered a Quill Ridge in large on 2 November (QC-31290). A week later it still says 'processing'. When will it be sent? Kieran"),
        g("09 08:50", None, "Front desk"),
        g("09 10:20", "Megan Hart", "Front desk"),
        a("09 10:25", "Megan Hart", "email", "Hi Kieran, sorry for the wait. I'll check with our online orders team and come back to you today. Megan"),
        s("09 10:25", "open"),
        n("09 10:26", "Megan Hart", "Jess, can you check stock for QC-31290?"),
        g("09 10:30", "Jess Okoro", "Online orders"),
        c("11 18:05", "email", "Hi Megan, you said you'd come back to me on Monday. It's Wednesday and the order still says processing. Is the bike in stock or not? Kieran"),
        c("12 13:30", "chat", "Hi, I've emailed twice about order QC-31290 and nobody has got back to me. Can you just tell me if the Quill Ridge in large is actually in stock?"),
        g("12 13:31", "Priya Nair", None),
        a("12 13:34", "Priya Nair", "chat", "I'm really sorry, I can see your emails. I'm checking with the warehouse now and I'll email you by the end of today."),
    ],
    as_of="13 11:00",
)

T(
    "Quill Tour pre-order date keeps moving",
    "Rebecca Lowe",
    ("orders", "high", True, "pre-order date slipped twice, reopened, a job start at risk, and two days without a reply"),
    [
        c("02 09:30", "email", "Hi, I pre-ordered a Quill Tour e-bike in September (QC-30877) and was told it would arrive in the first week of November. Is that still the case? I start a new job on 1 December and I'm planning to commute on it. Rebecca"),
        g("02 10:15", "Jess Okoro", "Online orders"),
        a("02 10:20", "Jess Okoro", "email", "Hi Rebecca, the supplier has moved the delivery to the week of 16 November. We'll dispatch it as soon as it lands, and bike delivery is free. Jess"),
        s("02 10:20", "solved"),
        c("17 08:05", "email", "Hi Jess, it's now the week of 16 November and I've had no dispatch email. Is the bike coming this week? Rebecca"),
        s("17 08:05", "open"),
        a("17 11:30", "Jess Okoro", "email", "Hi Rebecca, I'm sorry, the supplier has pushed it back again, to 30 November. I know that's tight for your start date. Jess"),
        s("17 11:30", "pending"),
        c("17 12:10", "email", "As I said in my first email, I start my new job on 1 December and the bike is how I'm getting there. If it arrives on the 30th I won't have time to fit the pedals and handlebars, let alone ride it in. Is there another Quill Tour in stock anywhere, or can I cancel and get my money back? Rebecca"),
        s("17 12:10", "open"),
        n("17 14:00", "Jess Okoro", "Megan, is the ex-demo Tour on the shop floor a medium? Could be an option for this customer."),
        g("17 14:05", "Megan Hart", "Front desk"),
    ],
    as_of="19 09:30",
)

T(
    "Click and collect order not there",
    "Arjun Mehta",
    ("orders", "normal", True, "two wasted trips to the shop, reopened, three people, and a promised call that never came"),
    [
        c("21 15:10", "web", "I came in today to collect click and collect order QC-31733 after getting the 'ready to collect' email, but the staff couldn't find it. They said they'd ring me. Arjun Mehta"),
        g("21 15:30", "Sam Whitlock", "Front desk"),
        a("21 15:35", "Sam Whitlock", "web", "Hi Arjun, I'm sorry about that. I've found it: it had been put on the workshop shelf by mistake. It's at the counter now and you can collect it any time. Sam"),
        s("21 15:35", "solved"),
        c("23 17:45", "phone", "Phone call: came in again this afternoon and the order wasn't at the counter. Second wasted trip. Wants it posted to his home instead, free of charge."),
        s("23 17:45", "open"),
        g("23 17:45", "Megan Hart", None),
        a("23 17:48", "Megan Hart", "phone", "Phone call: apologised and said I'd find the order and ring him back tomorrow morning."),
        n("23 17:50", "Megan Hart", "Can't find QC-31733 at the counter or on the workshop shelf. Jess, did it go back into stock?"),
        g("23 17:51", "Jess Okoro", "Online orders"),
        c("24 13:20", "email", "Nobody rang this morning as promised. I've now been to the shop twice for a £95 order. Please just post it to me. Arjun"),
    ],
    as_of="24 16:00",
)

T(
    "OUT OF STOCK after I paid??",
    "Connor Fitzgerald",
    ("orders", "normal", False, "an angry first email, but answered and sorted first thing the next morning"),
    [
        c("18 22:40", "email", "ABSOLUTE JOKE. I paid for the Quill Ridge an hour ago and now get an email saying it's OUT OF STOCK?? Why is your website selling things you don't have??? Sort it out."),
        g("19 09:05", "Jess Okoro", "Online orders"),
        a("19 09:12", "Jess Okoro", "email", "Hi Connor, I'm sorry, that's frustrating. The last large Quill Ridge sold in the shop the same evening and the website hadn't caught up. I've refunded the £1,299 in full (back on your card within 5 working days), and we have another large arriving on Tuesday. If you'd like it, I'll reserve it at the same price and deliver it free. Jess"),
        s("19 09:12", "pending"),
        c("19 10:02", "email", "Fine, yes, reserve it. Sorry for the caps, it was late. Connor"),
        s("19 10:02", "open"),
        a("19 10:15", "Jess Okoro", "email", "No problem at all. It's reserved under your name and I'll email you when it's dispatched on Tuesday. Jess"),
        s("19 10:15", "solved"),
    ],
)

T(
    "Help choosing my first road bike",
    "Ellie Marsh",
    ("orders", "low", False, "five chat messages in nine minutes, all answered; a happy customer booking a test ride"),
    [
        c("14 11:02", "chat", "Hi! I'm looking for my first road bike, budget about £1,300. Would the Quill Ridge work for road rides or is it more for gravel?"),
        g("14 11:03", "Sam Whitlock", "Front desk"),
        a("14 11:04", "Sam Whitlock", "chat", "Hi Ellie! The Quill Ridge is a gravel bike, but on the tyres it comes with it's a lovely road bike too, and it'll take wider tyres if you ever want to go off road. How tall are you?"),
        c("14 11:05", "chat", "5'6\". Is that a small or a medium?"),
        a("14 11:06", "Sam Whitlock", "chat", "Usually a small at your height, but it's best to try both. Do you want to book a test ride?"),
        c("14 11:07", "chat", "Yes please! Is tomorrow OK?"),
        a("14 11:08", "Sam Whitlock", "chat", "Tomorrow's Sunday, so we're open 10 to 4. I can book you in at 11. Just bring a photo ID."),
        c("14 11:09", "chat", "11 is perfect. Can I bring my own pedals?"),
        a("14 11:09", "Sam Whitlock", "chat", "Of course, we'll fit them for you."),
        c("14 11:10", "chat", "Amazing, thank you so much, you've been really helpful!"),
        a("14 11:11", "Sam Whitlock", "chat", "You're welcome, see you tomorrow at 11!"),
        s("14 11:15", "solved"),
    ],
)

T(
    "When is the helmet on QC-31512 due?",
    "James Holloway",
    ("orders", "low", False, "asked twice a day apart about a back order and answered in full; a bit slow, not high effort"),
    [
        c("13 10:30", "web", "Hi, my order QC-31512 says the children's helmet is on back order. Do you know when it'll be in? James"),
        g("13 10:30", None, "Front desk"),
        c("14 12:45", "email", "Hi again, just wondering if there's a date for the helmet on QC-31512? Thanks, James"),
        g("14 13:10", "Sam Whitlock", None),
        a("14 13:15", "Sam Whitlock", "email", "Hi James, sorry for the slow reply. The helmet is due in on Wednesday and we'll dispatch it the same day, so you should have it by the end of next week. Sam"),
        s("14 13:15", "solved"),
    ],
)

T(
    "Re: your order QC-31871",
    None,
    ("orders", "normal", None, "no history came through at all: the right answer is 'needs a human', not a score"),
    [],
    created="25 14:22",
    as_of="25 14:30",
    omit_history=True,
)
