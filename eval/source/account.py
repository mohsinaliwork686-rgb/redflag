from build import T, a, c, g, n, s

T(
    "Password reset link never arrives",
    "Darcy Wells",
    ("account", "normal", False, "a reset link sent by hand; sorted in under two hours"),
    [
        c("02 08:00", "email", "The reset password link never arrives. I've tried three times this morning. Darcy"),
        g("02 09:20", "Priya Nair", "Online orders"),
        a("02 09:25", "Priya Nair", "email", "Hi Darcy, I've sent a reset link from our side. It comes from accounts@quillbrookcycles.example, so check your spam folder if it isn't in your inbox. Priya"),
        s("02 09:25", "pending"),
        c("02 09:40", "email", "Got it, I'm in. Thanks!"),
        s("02 09:40", "open"),
        s("02 09:45", "solved"),
    ],
)

T(
    "Change the email on my account",
    "Emily Rowan",
    ("account", "low", False, "done in one reply"),
    [
        c("04 12:00", "web", "Please change the email on my account from emily.rowan@example.com to e.rowan@example.org."),
        g("04 12:30", "Priya Nair", "Online orders"),
        a("04 12:35", "Priya Nair", "web", "Hi Emily, done: your account now uses e.rowan@example.org. Priya"),
        s("04 12:35", "solved"),
    ],
)

T(
    "Early access to the Black Friday sale",
    "Sophie Tanner",
    ("account", "low", False, "a membership question, answered first thing"),
    [
        c("25 19:00", "email", "I'm a Quillbrook Club member. How do I get early access to the Black Friday sale? Sophie"),
        g("26 09:10", "Priya Nair", "Online orders"),
        a("26 09:15", "Priya Nair", "email", "Hi Sophie, the sale is open to members today, one day before everyone else. Log in to your account and the sale prices will show on the sale page. Priya"),
        s("26 09:15", "solved"),
    ],
)

T(
    "Gift voucher on the website?",
    "Ayesha Siddiqui",
    ("account", "low", False, "a quick chat"),
    [
        c("06 16:00", "chat", "Can I use a gift voucher on the website?"),
        g("06 16:00", "Jess Okoro", "Online orders"),
        a("06 16:01", "Jess Okoro", "chat", "Hi Ayesha, yes, there's a box for the voucher code at checkout."),
        c("06 16:02", "chat", "Found it, thanks!"),
        s("06 16:05", "solved"),
    ],
)

T(
    "Delete my account",
    "Hugo Langley",
    ("account", "low", False, "done in one reply"),
    [
        c("10 10:00", "email", "Please delete my account and any data you hold about me. Hugo Langley"),
        g("10 11:00", "Priya Nair", "Online orders"),
        a("10 11:10", "Priya Nair", "email", "Hi Hugo, I've deleted your account. We keep order records for 6 years for tax reasons, but they're no longer linked to a login and you won't get any more emails from us. Priya"),
        s("10 11:10", "solved"),
    ],
)

T(
    "What do I get with the Quillbrook Club?",
    "Ollie Garside",
    ("account", "low", False, "a membership question that arrived half an hour ago"),
    [
        c("12 19:00", "web", "How much is the Quillbrook Club and what do I get? Ollie"),
        g("12 19:00", None, "Front desk"),
    ],
    as_of="12 19:30",
)

T(
    "Cancel my club membership",
    "Rhian Bowen",
    ("account", "low", False, "cancelled inside 14 days and refunded in one reply"),
    [
        c("17 14:00", "email", "I joined the club last week but I'm moving away. Can I cancel and get my £20 back? Rhian"),
        g("17 14:30", "Priya Nair", "Online orders"),
        a("17 14:40", "Priya Nair", "email", "Hi Rhian, yes: you joined 8 days ago, and cancellations within 14 days get a full refund. I've cancelled it and refunded the £20 to your card; it'll arrive within 5 working days. Priya"),
        s("17 14:40", "solved"),
    ],
)

T(
    "Club discount on a bike?",
    "Kamal Hussain",
    ("account", "low", False, "a quick chat; not the answer he wanted, but no effort"),
    [
        c("21 12:00", "chat", "Does my club discount work on a new bike?"),
        g("21 12:00", "Sam Whitlock", "Front desk"),
        a("21 12:01", "Sam Whitlock", "chat", "Hi Kamal, sorry, the 10% club discount doesn't apply to bikes or servicing; it's for parts and accessories."),
        c("21 12:02", "chat", "Shame, ok, thanks anyway."),
        s("21 12:05", "solved"),
    ],
)

T(
    "My orders don't show in my account",
    "Elena Cardoso",
    ("account", "low", False, "guest orders linked in one reply"),
    [
        c("24 11:00", "web", "My orders don't show in my account. I've definitely bought things from you before. Elena"),
        g("24 11:30", "Priya Nair", "Online orders"),
        a("24 11:40", "Priya Nair", "web", "Hi Elena, your earlier orders were placed with guest checkout using the same email, so they weren't linked. I've linked them now, and you'll see all four under 'My orders'. Priya"),
        s("24 11:40", "solved"),
    ],
)

T(
    "Can't log in to see my order",
    "Tariq Hameed",
    ("account", "normal", True, "locked out for days; three emails and a chat, reopened, asked to explain it all again, and he needed the order for a warranty claim"),
    [
        c("03 18:00", "email", "I can't log in to my account. The password reset email says the link has expired every time I click it, even straight away. I need to see my order for a warranty claim. Tariq"),
        g("04 09:30", "Priya Nair", "Online orders"),
        a("04 09:40", "Priya Nair", "email", "Hi Tariq, sorry about that. I've sent you a fresh reset link; please try it in a private browser window. Priya"),
        s("04 09:40", "pending"),
        c("04 12:00", "email", "Same problem, the new link says expired too. Tariq"),
        s("04 12:00", "open"),
        a("04 15:00", "Priya Nair", "email", "Hi Tariq, I've reset your password by hand. Your temporary password is in a separate email. Priya"),
        s("04 15:00", "solved"),
        c("06 19:00", "email", "The temporary password doesn't work either. I've tried three times and now the account is locked. I still can't see my order. Tariq"),
        s("06 19:00", "open"),
        g("07 10:00", "Jess Okoro", None),
        a("07 10:15", "Jess Okoro", "email", "Hi Tariq, could you tell me what happens when you try to log in? Jess"),
        s("07 10:15", "pending"),
        c("07 11:30", "chat", "I've already explained this in three emails. The reset links say expired, the temporary password doesn't work and now I'm locked out. Can someone actually fix it? I just need my order number for a warranty claim."),
        s("07 11:30", "open"),
        g("07 11:31", "Priya Nair", None),
        a("07 11:35", "Priya Nair", "chat", "I'm really sorry, Tariq. Your order number is QC-29140 and I'm emailing you the receipt now. I'll unlock the account today and email you when it's done."),
    ],
    as_of="09 09:00",
)

T(
    "Club discount not applied",
    "Simon Kerr",
    ("account", "normal", True, "the club discount missed twice and a £12 refund that still hasn't come; reopened twice in two weeks"),
    [
        c("02 20:00", "email", "Hi, I'm a club member but the 10% discount didn't apply when I bought a helmet and lights (QC-31236, £120). Can you refund the £12? Simon Kerr"),
        g("03 10:00", "Priya Nair", "Online orders"),
        a("03 10:10", "Priya Nair", "email", "Hi Simon, sorry about that: your membership wasn't linked to your login. I've linked it and asked our returns team to refund the £12. Priya"),
        s("03 10:10", "solved"),
        n("03 10:12", "Priya Nair", "Lena, please refund £12 on QC-31236 (missed club discount)."),
        g("03 10:13", "Lena Brooks", "Returns"),
        c("11 18:00", "email", "Hi Priya, no refund yet, and it's been over a week. Simon"),
        s("11 18:00", "open"),
        a("12 10:00", "Lena Brooks", "email", "Hi Simon, I'm sorry, I've just processed it. It'll be back on your card within 5 working days. Lena"),
        s("12 10:00", "solved"),
        c("19 09:00", "email", "Still nothing, and I bought brake pads yesterday and the discount didn't apply again. So now it's two refunds. Simon"),
        s("19 09:00", "open"),
        g("19 10:00", "Priya Nair", "Online orders"),
    ],
    as_of="20 09:00",
)

T(
    "Members' sale says 'members only'",
    "Fiona Gale",
    ("account", "high", True, "a member locked out of early access on the one day it matters; three channels, three people, and the item sold out"),
    [
        c("26 09:30", "chat", "Hi, I'm a club member but the sale page says 'members only' when I'm logged in. Can you help?"),
        g("26 09:31", "Jess Okoro", "Online orders"),
        a("26 09:33", "Jess Okoro", "chat", "Hi Fiona, sorry about that! A few members are seeing this. I'll pass it to Priya, who looks after accounts, and she'll email you."),
        s("26 09:33", "open"),
        g("26 09:34", "Priya Nair", None),
        c("26 13:00", "email", "Hi, I'm still locked out of the members' sale. The jacket I wanted is now sold out in my size. Fiona"),
        c("26 16:30", "phone", "Phone call: hasn't had the email she was promised this morning and still can't see sale prices. Early access ends tonight and the sale opens to everyone tomorrow. Asked what the point of membership is."),
        g("26 16:30", "Megan Hart", "Front desk"),
        a("26 16:34", "Megan Hart", "phone", "Phone call: apologised and said I'd ask Priya to ring her before we close."),
    ],
    as_of="26 17:30",
)

T(
    "Charged twice for my e-bike",
    "Nicola Strand",
    ("account", "high", True, "two messages, but £2,400 taken twice and the customer needs it for rent next week"),
    [
        c("22 20:40", "email", "Hi, I bought a Quill Tour e-bike on your website this evening (QC-31781) and I've been charged twice: two payments of £2,400. That's my rent money for next week. Please refund one of them as soon as possible. Nicola"),
        g("22 20:40", None, "Online orders"),
        c("23 08:15", "chat", "Hi, I emailed last night about being charged twice for an e-bike, £4,800 in total. Is anyone there?"),
    ],
    as_of="23 09:05",
)

T(
    "New address won't save",
    "Bryony Keane",
    ("account", "low", False, "switched from the web form to chat for speed; fixed in 15 minutes"),
    [
        c("17 10:00", "web", "I can't save a new delivery address in my account; it just says 'error'. Bryony"),
        c("17 10:10", "chat", "Hi, I sent a form a few minutes ago but thought chat might be quicker: my new address won't save in my account."),
        g("17 10:11", "Priya Nair", "Online orders"),
        a("17 10:15", "Priya Nair", "chat", "Hi Bryony, we have a bug with postcodes typed without a space. If you add the space it'll save, and we're fixing the bug today."),
        c("17 10:17", "chat", "That worked, thanks!"),
        s("17 10:20", "solved"),
    ],
)
