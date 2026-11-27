from build import T, a, c, g, n, s

T(
    "How do I return a jacket?",
    "Alfie Dixon",
    ("returns", "low", False, "a returns question, answered within the hour"),
    [
        c("02 15:00", "email", "Hi, the rain jacket I ordered (QC-31201) is too big. How do I return it? Alfie"),
        g("02 15:40", "Lena Brooks", "Returns"),
        a("02 15:45", "Lena Brooks", "email", "Hi Alfie, you can return it within 30 days for a full refund, as long as it's unused and in its original packaging. Post it back with your order number or bring it to the shop. The refund goes back to your card within 5 working days of us receiving it. Lena"),
        s("02 15:45", "solved"),
    ],
)

T(
    "When will my refund arrive?",
    "Elif Demir",
    ("returns", "low", False, "a refund question inside the 5 working days, answered in half an hour"),
    [
        c("04 10:00", "web", "I returned a saddle on Monday. When will I get my refund?"),
        g("04 10:30", "Lena Brooks", "Returns"),
        a("04 10:35", "Lena Brooks", "web", "Hi Elif, we received it on Monday, and refunds go back to the original payment method within 5 working days, so by next Monday at the latest. Lena"),
        s("04 10:35", "solved"),
    ],
)

T(
    "Returning sale gloves",
    "Finn Rourke",
    ("returns", "low", False, "a short chat about the sale returns rule"),
    [
        c("07 13:00", "chat", "Can I return gloves I bought in the sale last week?"),
        g("07 13:00", "Sam Whitlock", "Front desk"),
        a("07 13:01", "Sam Whitlock", "chat", "Hi Finn, yes, sale items can be returned within 14 days. They're refunded as store credit rather than money, unless they're faulty."),
        c("07 13:02", "chat", "Ok, store credit's fine. Thanks."),
        s("07 13:05", "solved"),
    ],
)

T(
    "Returning a bike I've ridden",
    "Ian Fletcher",
    ("returns", "normal", False, "a bike return inside the rules, answered the next morning"),
    [
        c("10 18:00", "email", "I bought a Quill Roam two weeks ago and it's just not comfortable for me. I've ridden it about 30 km. Can I return it? Ian"),
        g("11 09:20", "Lena Brooks", "Returns"),
        a("11 09:30", "Lena Brooks", "email", "Hi Ian, yes: bikes can be returned within 30 days if they've been ridden less than 50 km. Bring it back to the shop with your receipt and we'll refund you within 5 working days. If it's the fit, we're also happy to swap it for a different size or model. Lena"),
        s("11 09:30", "solved"),
    ],
)

T(
    "Return a helmet I've worn once",
    "Jade Osei",
    ("returns", "low", False, "not returnable, explained, and the customer accepted"),
    [
        c("12 13:00", "email", "I wore my new helmet for one ride and it gives me a headache. Can I return it? Jade"),
        g("12 14:00", "Lena Brooks", "Returns"),
        a("12 14:05", "Lena Brooks", "email", "Hi Jade, I'm sorry, helmets that have been worn can't be returned, for hygiene and safety reasons. If you bring it in, we can try adjusting the fit pads and the dial, which often helps. Lena"),
        s("12 14:05", "pending"),
        c("12 14:30", "email", "Understood, I'll bring it in on Saturday. Jade"),
        s("12 14:30", "open"),
        s("12 14:40", "solved"),
    ],
)

T(
    "Swap gloves for a bigger size",
    "Leah Simmons",
    ("returns", "low", False, "answered on the call"),
    [
        c("13 11:00", "phone", "Phone call: wants to swap her winter gloves for a larger size."),
        g("13 11:00", "Megan Hart", "Front desk"),
        a("13 11:02", "Megan Hart", "phone", "Phone call: told her to bring them in unused with the receipt any time within 30 days and we'll swap them."),
        s("13 11:03", "solved"),
    ],
)

T(
    "Return an online order in the shop?",
    "Noah Brennan",
    ("returns", "low", False, "one question, answered in half an hour"),
    [
        c("16 09:00", "web", "Can I return something I bought online to the shop instead of posting it?"),
        g("16 09:30", "Megan Hart", "Front desk"),
        a("16 09:32", "Megan Hart", "web", "Hi Noah, yes, just bring it in with your order number. Megan"),
        s("16 09:32", "solved"),
    ],
)

T(
    "Returning a fork with a cut steerer",
    "Rachel Imrie",
    ("returns", "low", False, "not returnable, explained in one reply"),
    [
        c("17 16:00", "email", "Your workshop cut the steerer on the new fork I bought last week, and I've now decided I want a different fork. Can I return it? Rachel"),
        g("17 16:30", "Lena Brooks", "Returns"),
        a("17 16:35", "Lena Brooks", "email", "Hi Rachel, I'm sorry, anything we've cut to size, such as a steerer tube, can't be returned. We'd be happy to help you choose a different fork and fit it. Lena"),
        s("17 16:35", "solved"),
    ],
)

T(
    "Front light won't charge",
    "Stuart Lyle",
    ("returns", "low", False, "a faulty item, sorted in one reply"),
    [
        c("18 12:00", "email", "My front light (bought 2 months ago) won't charge any more. Can I return it? Stuart"),
        g("18 12:40", "Lena Brooks", "Returns"),
        a("18 12:45", "Lena Brooks", "email", "Hi Stuart, yes: faulty items can be returned at any time within the warranty period. Post it back or bring it in with your order number and we'll refund or replace it, whichever you prefer. Lena"),
        s("18 12:45", "solved"),
    ],
)

T(
    "Refund to a different card",
    "Umar Farouk",
    ("returns", "low", False, "one question sent before opening, not yet answered"),
    [
        c("19 08:00", "email", "Hi, I'm returning a pump but the card I paid with has been cancelled. Can the refund go to a different card? Umar"),
        g("19 08:00", None, "Returns"),
    ],
    as_of="19 08:50",
)

T(
    "Still no refund for my returned bike",
    "Amira Hassan",
    ("returns", "high", True, "a £649 refund three weeks late; reopened, told twice it was on its way, three teams, and she has borrowed money for rent"),
    [
        c("09 12:00", "email", "Hi, I returned my Quill Roam to the shop on 30 October and was told the £649 refund would take 5 working days. It's been 6 working days and nothing has arrived. Amira Hassan"),
        g("09 13:00", "Lena Brooks", "Returns"),
        a("09 13:10", "Lena Brooks", "email", "Hi Amira, I can see the return. The refund was processed on 3 November, so it should reach your account any day now. Lena"),
        s("09 13:10", "solved"),
        c("13 17:00", "email", "Still no refund. I've checked with my bank and they say nothing has been sent. Amira"),
        s("13 17:00", "open"),
        a("16 09:55", "Lena Brooks", "email", "Hi Amira, I'm sorry, the refund failed. I'm asking our online team to reissue it today. Lena"),
        n("16 10:00", "Lena Brooks", "Refund shows as failed in the payment system. Priya, can you reissue it?"),
        g("16 10:02", "Priya Nair", "Online orders"),
        c("19 19:30", "email", "It's now three weeks since I returned the bike. I've been told twice it's on its way. I need that £649 for my rent. Can someone please tell me what is actually happening? Amira"),
        c("20 11:00", "phone", "Phone call: rang because there's been no reply to her email last night. Upset; says she has had to borrow money for her rent."),
        g("20 11:00", "Megan Hart", "Front desk"),
        a("20 11:05", "Megan Hart", "phone", "Phone call: apologised and said I'd find out from Priya where the refund is and ring her back by 2pm."),
    ],
    as_of="20 11:20",
)

T(
    "Charged for three pumps, ordered two",
    "Harry Lister",
    ("returns", "normal", True, "a £25 overcharge refunded twice on paper but never arrived; reopened twice in two weeks"),
    [
        c("10 10:00", "email", "Hi, I ordered two mini pumps (QC-31466) but I've been charged for three: £75 instead of £50. Can you refund the extra £25? Harry"),
        g("10 11:00", "Jess Okoro", "Online orders"),
        a("10 11:10", "Jess Okoro", "email", "Hi Harry, sorry about that, there was a duplicate line on the order. I've refunded £25; it'll be back on your card within 5 working days. Jess"),
        s("10 11:10", "solved"),
        c("19 09:15", "email", "Hi Jess, the £25 still hasn't arrived, and it's been 7 working days. Harry"),
        s("19 09:15", "open"),
        g("19 10:00", "Lena Brooks", "Returns"),
        a("19 10:30", "Lena Brooks", "email", "Hi Harry, I've checked and the refund wasn't processed. I've done it now and it'll be with you within 5 working days. Sorry. Lena"),
        s("19 10:30", "solved"),
        c("26 20:10", "email", "Still nothing, and it's been over two weeks. This is the third time I'm writing about £25 you took by mistake. Harry"),
        s("26 20:10", "open"),
    ],
    as_of="27 09:00",
)

T(
    "Returning my custom wheelset",
    "Sean Gallagher",
    ("returns", "normal", True, "a policy dispute that keeps coming back: reopened twice, three people, and a request for the owner nobody has answered"),
    [
        c("04 11:00", "email", "I'd like to return the custom wheelset you built for me last month. I've changed bikes and don't need them. They've never been ridden. Sean Gallagher"),
        g("04 11:30", "Lena Brooks", "Returns"),
        a("04 11:40", "Lena Brooks", "email", "Hi Sean, I'm sorry, wheels built to order can't be returned; it's in our returns policy and was mentioned when you ordered them. Since they're unused, you may be able to sell them on. Lena"),
        s("04 11:40", "solved"),
        c("05 09:00", "email", "They're unused and in the box. Every other shop I've used takes returns on unused items. I'd like this looked at again by someone more senior. Sean"),
        s("05 09:00", "open"),
        g("05 10:00", "Megan Hart", "Front desk"),
        a("05 10:30", "Megan Hart", "email", "Hi Sean, I've looked at this again. I'm afraid the policy is the same for everyone: custom builds and wheels built to order can't be returned. Megan"),
        s("05 10:30", "solved"),
        c("07 11:00", "chat", "I've emailed twice about returning my wheels and I'm getting the same copy-and-paste answer. Who owns the shop? I want to speak to them."),
        s("07 11:00", "open"),
        g("07 11:02", "Sam Whitlock", None),
        a("07 11:05", "Sam Whitlock", "chat", "I'm sorry, Sean. I'll pass your message to the owner on Monday."),
        c("09 18:00", "email", "Nobody has contacted me. Third time asking. Sean"),
    ],
    as_of="10 09:00",
)

T(
    "Return rejected as used",
    "Nadia Kowalski",
    ("returns", "normal", True, "a return wrongly rejected; asked for photos twice after sending them, reopened, three teams"),
    [
        c("16 11:00", "email", "Hi, you've rejected my return of cycling shoes (QC-31420) as 'used'. They were only tried on indoors, on carpet, and the soles are spotless. Photos attached. Can you look again? Nadia"),
        g("16 11:40", "Lena Brooks", "Returns"),
        a("16 11:50", "Lena Brooks", "email", "Hi Nadia, the shoes came back with marks on the cleats, so the return was declined. Lena"),
        s("16 11:50", "solved"),
        c("16 13:15", "email", "There are no cleats fitted, so there can't be marks on them. I already sent photos showing the soles. Did anyone open them? Nadia"),
        s("16 13:15", "open"),
        g("17 10:00", "Jess Okoro", "Online orders"),
        a("17 10:10", "Jess Okoro", "email", "Hi Nadia, I'm sorry, could you send photos of the soles so I can check? Jess"),
        s("17 10:10", "pending"),
        c("17 12:30", "phone", "Phone call: has now been asked for photos twice after sending them with her first email. Wants someone to look at the shoes themselves, not photos."),
        s("17 12:30", "open"),
        g("17 12:30", "Megan Hart", "Front desk"),
        a("17 12:35", "Megan Hart", "phone", "Phone call: apologised and said I'll look at the shoes in the returns room myself and email her today."),
        n("17 15:00", "Megan Hart", "Checked the shoes: no cleats, soles clean. The rejection note was for a different order. Lena, please refund QC-31420."),
        g("17 15:01", "Lena Brooks", "Returns"),
    ],
    as_of="18 09:30",
)

T(
    "Swap a kids' bike for the next size up",
    "Priyanka Desai",
    ("returns", "low", False, "five chat messages in nine minutes sorting a size swap; quick, friendly, no effort"),
    [
        c("21 10:30", "chat", "Hi! I bought a Quill Junior 20 for my daughter last week but she's shot up and it's already too small. Can I swap it for the 24?"),
        g("21 10:31", "Sam Whitlock", "Front desk"),
        a("21 10:32", "Sam Whitlock", "chat", "Hi Priyanka! Yes: bikes ridden less than 50 km can be returned within 30 days, so a swap is no problem. Has she ridden it much?"),
        c("21 10:33", "chat", "Only round the park a few times, so definitely under 50!"),
        a("21 10:34", "Sam Whitlock", "chat", "Perfect. Bring it in with the receipt and we'll swap it for a 24. The 24 is £329 and the 20 was £289, so it's £40 more."),
        c("21 10:35", "chat", "Great! Can I bring her so she can try the 24?"),
        a("21 10:36", "Sam Whitlock", "chat", "Please do, that's the best way. We're open till 6 today and 10 to 4 tomorrow."),
        c("21 10:37", "chat", "We'll come this afternoon. Do I need the box?"),
        a("21 10:38", "Sam Whitlock", "chat", "No need for the box for a bike, just the receipt."),
        c("21 10:39", "chat", "Amazing. You've been brilliant, thank you!"),
        s("21 10:45", "solved"),
    ],
)

T(
    "Disgusted by your returns policy",
    "Beatrice Nolan",
    ("returns", "low", False, "an angry email about the sale returns rule, answered politely the next morning; one message, no effort"),
    [
        c("24 21:15", "email", "Disgusted by your returns policy. I bought a jersey in your sale on Saturday, it doesn't fit, and now you're telling me I only get STORE CREDIT? That's theft. I want my money back."),
        g("25 09:30", "Lena Brooks", "Returns"),
        a("25 09:40", "Lena Brooks", "email", "Hi Beatrice, I'm sorry it doesn't fit. Sale items can be returned within 14 days and are refunded as store credit rather than money, unless they're faulty; it's on the sale pages and in our returns policy. You can use the credit on anything in the shop or online. Lena"),
        s("25 09:40", "solved"),
    ],
)

T(
    "Has my shoe refund been sent?",
    "Joe Kettering",
    ("returns", "low", False, "asked once about a refund inside the 5 working days, then confirmed it arrived"),
    [
        c("19 15:00", "email", "Hi, I returned a pair of shoes on Monday. Has the refund been sent? Joe"),
        g("19 15:30", "Lena Brooks", "Returns"),
        a("19 15:40", "Lena Brooks", "email", "Hi Joe, yes, it was processed yesterday, so it should reach your card by Monday. Lena"),
        s("19 15:40", "pending"),
        c("23 12:00", "email", "Got it this morning, thanks Lena. Joe"),
        s("23 12:00", "open"),
        s("23 12:10", "solved"),
    ],
)
