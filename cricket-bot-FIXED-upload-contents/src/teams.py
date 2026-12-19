"""Bundled international, IPL 2027 and BBL|16 squads; player lists are not live team sheets."""

import zlib

# Roles registered by _squad() below; merged into ROLES further down.
_NEW_ROLES: dict[str, str] = {}


def _squad(bat: str = "", wk: str = "", ar: str = "", bowl: str = "") -> list[str]:
    """Build a roster from role-grouped, comma-separated names.

    The roster order is also the batting order (selected XIs are kept in roster
    order), so list batters first, then keepers, all-rounders and bowlers.
    """
    players: list[str] = []
    for code, names in (("BAT", bat), ("WK", wk), ("AR", ar), ("BOWL", bowl)):
        for name in (part.strip() for part in names.split(",")):
            if name and name not in players:
                players.append(name)
                _NEW_ROLES[name] = code
    return players


TEAMS = {
    "india": {
        "name": "India",
        "league": "international",
        "logo": "🇮🇳",
        "players": _squad(
            bat="Abhishek Sharma, Yashasvi Jaiswal, Shubman Gill, Suryakumar Yadav, Tilak Varma, Rinku Singh",
            wk="Sanju Samson, Ishan Kishan",
            ar="Hardik Pandya, Shivam Dube, Axar Patel, Washington Sundar, Nitish Kumar Reddy",
            bowl="Jasprit Bumrah, Arshdeep Singh, Varun Chakravarthy, Kuldeep Yadav, Harshit Rana",
        ),
    },
    "australia": {
        "name": "Australia",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Mitchell Marsh", "Xavier Bartlett", "Mahli Beardman", "Nikhil Chaudhary",
"Tim David", "Joel Davies", "Jack Edwards", "Nathan Ellis",
"Jake Fraser-McGurk", "Sam Harper", "Spencer Johnson", "Mitchell Owen",
"Lachlan Shaw", "Adam Zampa",

        ],
    },
    "england": {
        "name": "England",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Harry Brook", "Tom Banton", "James Coles", "Jordan Cox",
"Henry Crocombe", "Sam Curran", "Liam Dawson", "Aneurin Donald",
"Eddie Jack", "Will Jacks", "Jamie Overton", "Adil Rashid",
"Thomas Rew", "Phil Salt", "Luke Wood",

        ],
    },
    "pakistan": {
        "name": "Pakistan",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Sahibzada Farhan", "Abdul Samad", "Fakhar Zaman", "Hasan Nawaz",
"Khawaja Nafay", "Arafat Minhas", "Maaz Sadaqat", "Mohammad Imran",
"Saim Ayub", "Shadab Khan", "Abrar Ahmed", "Naseem Shah",
"Razaullah", "Salman Mirza", "Sufyan Moqim",
        ],
    },
    "new_zealand": {
        "name": "New Zealand",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Mitchell Santner", "Finn Allen", "Mark Chapman", "Devon Conway",
"Jacob Duffy", "Lockie Ferguson", "Matt Henry", "Kyle Jamieson",
"Cole McConchie", "Daryl Mitchell", "James Neesham", "Glenn Phillips",
"Rachin Ravindra", "Tim Seifert", "Ish Sodhi",
        ],
    },
    "south_africa": {
        "name": "South Africa",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Aiden Markram", "Corbin Bosch", "Dewald Brevis", "Quinton de Kock",
"Marco Jansen", "George Linde", "Keshav Maharaj", "Kwena Maphaka",
"David Miller", "Lungi Ngidi", "Anrich Nortje", "Kagiso Rabada",
"Ryan Rickelton", "Jason Smith", "Tristan Stubbs",
        ],
    },
    "sri_lanka": {
        "name": "Sri Lanka",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Kusal Mendis", "Kamil Mishara", "Sineth Jayawardena", "Lahiru Udara",
"Sahan Arachchige", "Kamindu Mendis", "Dasun Shanaka", "Chamindu Wickramasinghe",
"Dushmantha Chameera", "Binura Fernando", "Eshan Malinga", "Maheesh Theekshana",
"Nuwan Thushara", "Vijayakanth Viyaskanth", "Dunith Wellalage",
        ],
    },
    "west_indies": {
        "name": "West Indies",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Nicholas Pooran", "Shai Hope", "Andre Russell", "Jason Holder",
            "Rovman Powell", "Shimron Hetmyer", "Alzarri Joseph", "Akeal Hosein",
            "Brandon King", "Romario Shepherd", "Kyle Mayers", "Evin Lewis",
            "Gudakesh Motie", "Johnson Charles", "Obed McCoy",
        ],
    },
    "bangladesh": {
        "name": "Bangladesh",
        "league": "international",
        "logo": "🌏",
        "players": [
            "Litton Das", "Nurul Hasan", "Parvez Hossain Emon", "Tanzid Hasan",
"Towhid Hridoy", "Mahedi Hasan", "Nasum Ahmed", "Rishad Hossain",
"Saif Hassan", "Shamim Hossain", "Abdul Gaffar Saqlain", "Mustafizur Rahman",
"Nahid Rana", "Shoriful Islam", "Taskin Ahmed",
        ],
    },
    "afghanistan": {
        "name": "Afghanistan",
        "league": "international",
        "logo": "🌏",
        "players": [
           "Rashid Khan", "Noor Ahmad", "Abdullah Ahmadzai", "Sediqullah Atal",
"Fazalhaq Farooqi", "Rahmanullah Gurbaz", "Naveen-ul-Haq", "Mohammad Ishaq",
"Shahidullah Kamal", "Mohammad Nabi", "Gulbadin Naib", "Azmatullah Omarzai",
"Mujeeb Ur Rahman", "Darwish Rasooli", "Ibrahim Zadran",
        ],
    },
    "mumbai_indians": {
        "name": "Mumbai Indians",
        "league": "ipl",
        "logo": "🔵",
        "players": _squad(
            bat="Rohit Sharma, Suryakumar Yadav, Tilak Varma, Sherfane Rutherford",
            wk="Quinton de Kock, Ryan Rickelton",
            ar="Will Jacks, Naman Dhir, Corbin Bosch, Mitchell Santner, Shardul Thakur, Raj Angad Bawa",
            bowl="Jasprit Bumrah, Arshdeep Singh, Matheesha Pathirana, Ashwani Kumar, Raghu Sharma, Jhathavedh Subramanyan",
        ),
    },
    "chennai_super_kings": {
        "name": "Chennai Super Kings",
        "league": "ipl",
        "logo": "🟡",
        "players": _squad(
            bat="Ruturaj Gaikwad, Ayush Mhatre, Dewald Brevis, Kartik Sharma, Sarfaraz Khan, Nitish Rana",
            wk="Sanju Samson, Urvil Patel",
            ar="Shivam Dube, Jamie Overton, Samant Jakhar, Nathan Smith",
            bowl="Noor Ahmad, Rahul Chahar, Akeal Hosein, Avesh Khan, Anshul Kamboj, Mukesh Choudhary, Tushar Deshpande, Gurjapneet Singh, Shreyas Gopal",
        ),
    },
    "royal_challengers_bengaluru": {
        "name": "Royal Challengers Bengaluru",
        "league": "ipl",
        "logo": "🔴",
        "players": _squad(
            bat="Virat Kohli, Rajat Patidar, Devdutt Padikkal, Tim David, Shahrukh Khan",
            wk="Phil Salt, Jitesh Sharma, Jordan Cox",
            ar="Venkatesh Iyer, Krunal Pandya, Romario Shepherd, Tom Curran",
            bowl="Bhuvneshwar Kumar, Josh Hazlewood, Jacob Duffy, Yash Dayal, Suyash Sharma, Nuwan Thushara, Rasikh Dar",
        ),
    },
    "kolkata_knight_riders": {
        "name": "Kolkata Knight Riders",
        "league": "ipl",
        "logo": "🟣",
        "players": _squad(
            bat="Rinku Singh, Finn Allen, Angkrish Raghuvanshi, Rovman Powell, Manish Pandey, Dan Lawrence, Rahul Tripathi, Nehal Wadhera",
            wk="Tim Seifert",
            ar="Sunil Narine, Cameron Green, Ben Stokes, Ramandeep Singh, Anukul Roy",
            bowl="Varun Chakravarthy, Harshit Rana, Vaibhav Arora, Kartik Tyagi, Shamar Joseph",
        ),
    },
    "rajasthan_royals": {
        "name": "Rajasthan Royals",
        "league": "ipl",
        "logo": "🩷",
        "players": _squad(
            bat="Yashasvi Jaiswal, Vaibhav Sooryavanshi, Shubham Dubey, Aman Rao Perala",
            wk="Dhruv Jurel, Lhuan-dre Pretorius, Donovan Ferreira",
            ar="Riyan Parag, Ravindra Jadeja, Dasun Shanaka, James Coles",
            bowl="Jofra Archer, Mohammed Shami, Sandeep Sharma, Nandre Burger, Nahid Rana, Ravi Bishnoi, Brijesh Sharma, Sushant Mishra",
        ),
    },
    "sunrisers_hyderabad": {
        "name": "Sunrisers Hyderabad",
        "league": "ipl",
        "logo": "🟠",
        "players": _squad(
            bat="Aniket Verma, Smaran Ravichandran, Shimron Hetmyer",
            wk="Ishan Kishan, Heinrich Klaasen, Shai Hope, Abhishek Porel, Salil Arora",
            ar="Abhishek Sharma, Nitish Kumar Reddy, Rachin Ravindra, Brydon Carse, Harsh Dubey",
            bowl="Pat Cummins, Khaleel Ahmed, Nathan Ellis, T Natarajan, Eshan Malinga, Sakib Hussain, Praful Hinge",
        ),
    },
    "delhi_capitals": {
        "name": "Delhi Capitals",
        "league": "ipl",
        "logo": "🔷",
        "players": _squad(
            bat="David Miller, Tristan Stubbs, Prithvi Shaw, Sameer Rizvi, Ashutosh Sharma, Madhav Tiwari",
            wk="KL Rahul, Rishabh Pant",
            ar="Axar Patel, Vipraj Nigam, Tripurana Vijay",
            bowl="Kyle Jamieson, Lungi Ngidi, Mukesh Kumar, Zeeshan Ansari, Auqib Dar, Jaydev Unadkat, Mahli Beardman",
        ),
    },
    "gujarat_titans": {
        "name": "Gujarat Titans",
        "league": "ipl",
        "logo": "🌊",
        "players": _squad(
            bat="Shubman Gill, Sai Sudharsan, Glenn Phillips",
            wk="Jos Buttler, Tom Banton, Anuj Rawat, Kumar Kushagra",
            ar="Rashid Khan, Washington Sundar, Jason Holder, Rahul Tewatia, Jayant Yadav",
            bowl="Kagiso Rabada, Mohammed Siraj, Prasidh Krishna, Anrich Nortje, Harshal Patel, Sai Kishore, Manav Suthar",
        ),
    },
    "lucknow_super_giants": {
        "name": "Lucknow Super Giants",
        "league": "ipl",
        "logo": "🩵",
        "players": _squad(
            bat="Aiden Markram, Ayush Badoni, Abdul Samad",
            wk="Nicholas Pooran, Josh Inglis",
            ar="Mitchell Marsh, Sam Curran, Arjun Tendulkar, Shahbaz Ahmed, Arshin Kulkarni",
            bowl="Kuldeep Yadav, Mayank Yadav, Mohsin Khan, Prince Yadav, Deepak Chahar, Spencer Johnson, Dushmantha Chameera, Digvesh Rathi",
        ),
    },
    "punjab_kings": {
        "name": "Punjab Kings",
        "league": "ipl",
        "logo": "🔺",
        "players": _squad(
            bat="Shreyas Iyer, Priyansh Arya, Shashank Singh",
            wk="Prabhsimran Singh, Vishnu Vinod",
            ar="Hardik Pandya, Marcus Stoinis, Marco Jansen, Cooper Connolly, Azmatullah Omarzai, Harpreet Brar, Nikhil Chaudhary",
            bowl="Yuzvendra Chahal, Trent Boult, Akash Deep, Xavier Bartlett, Yash Thakur, Vijaykumar Vyshak, Ben Dwarshuis",
        ),
    },
    "adelaide_strikers": {
        "name": "Adelaide Strikers",
        "league": "bbl",
        "logo": "🔵",
        "players": _squad(
            bat="Mark Chapman, Mackenzie Harvey, Thomas Kelly, Jason Sangha, Harjas Singh",
            wk="Alex Carey",
            ar="Matt Short, Ben Stokes, Liam Scott, Jerrssis Wadia",
            bowl="Haris Rauf, Lloyd Pope, Tom Straker, Henry Thornton",
        ),
    },
    "brisbane_heat": {
        "name": "Brisbane Heat",
        "league": "bbl",
        "logo": "🔥",
        "players": _squad(
            bat="Usman Khawaja, Marnus Labuschagne, Matt Renshaw, Max Bryant, Tim Robinson, Nathan McSweeney, Bevon Jacobs",
            wk="Jimmy Peirson",
            ar="Tom Curran, Jack Wildermuth, Michael Neser, Lachlan Hearne, Hugh Weibgen",
            bowl="Spencer Johnson, Xavier Bartlett, Matthew Kuhnemann, Callum Vidler, Tom Balkin",
        ),
    },
    "hobart_hurricanes": {
        "name": "Hobart Hurricanes",
        "league": "bbl",
        "logo": "🟣",
        "players": _squad(
            bat="Tim David, Jake Weatherald, Tim Ward, Nick Hobson",
            wk="Ben McDermott, Shai Hope",
            ar="Mitchell Owen, Beau Webster, Nikhil Chaudhary, Rishad Hossain",
            bowl="Nathan Ellis, Adam Zampa, Riley Meredith, Billy Stanlake, Marcus Bean, Iain Carlisle, Will Prestwidge",
        ),
    },
    "melbourne_renegades": {
        "name": "Melbourne Renegades",
        "league": "bbl",
        "logo": "🔴",
        "players": _squad(
            bat="Jake Fraser-McGurk, Josh Brown, Harry Dixon, Caleb Jewell",
            wk="Jonny Bairstow",
            ar="Will Sutherland, Michael Bracewell, Sam Elliott, Ben Manenti, Oliver Peake",
            bowl="Mustafizur Rahman, Michael Archer, Brendan Doggett, Callum Stow, Gurinder Sandhu",
        ),
    },
    "melbourne_stars": {
        "name": "Melbourne Stars",
        "league": "bbl",
        "logo": "⭐",
        "players": _squad(
            bat="Finn Allen, Campbell Kellaway, Tom Rogers",
            wk="Sam Harper",
            ar="Marcus Stoinis, Glenn Maxwell, Shadab Khan, Jamie Overton, Hilton Cartwright",
            bowl="Craig Overton, Mitchell Swepson, Todd Murphy, Peter Siddle, Liam Hatcher, Austin Anlezark, Mark Steketee, Tom Whitney",
        ),
    },
    "perth_scorchers": {
        "name": "Perth Scorchers",
        "league": "bbl",
        "logo": "🟠",
        "players": _squad(
            bat="Ashton Turner, Zak Crawley, Aneurin Donald, Calvin Harrison, Joel Curtis, Albert Esterhuysen",
            ar="Mitchell Marsh, Cooper Connolly, Aaron Hardie, Ashton Agar, Will Malajczuk",
            bowl="Jhye Richardson, Lance Morris, Joel Paris, Mahli Beardman, Brody Couch",
        ),
    },
    "sydney_sixers": {
        "name": "Sydney Sixers",
        "league": "bbl",
        "logo": "🩷",
        "players": _squad(
            bat="Steve Smith, Joel Davies, Oliver Davies, Riley Kingsell, Lachlan Shaw, Jordan Silk",
            wk="Josh Philippe, Tim Seifert",
            ar="Jack Edwards, Hayden Kerr, Sean Abbott, Chris Jordan",
            bowl="Ben Dwarshuis, Fergus O'Neill, Jafer Chohan",
        ),
    },
    "sydney_thunder": {
        "name": "Sydney Thunder",
        "league": "bbl",
        "logo": "⚡",
        "players": _squad(
            bat="David Warner, Cameron Bancroft, Sam Konstas, Nic Maddinson",
            wk="Sam Billings, Matthew Gilkes",
            ar="Chris Green, Daniel Sams, Ryan Hadley, Will Salzmann",
            bowl="Trent Boult, Lockie Ferguson, Tanveer Sangha, Harry Hoekstra, Aidan O'Connor",
        ),
    },
}

PITCHES = {
    "balanced": {"name": "Balanced", "modifiers": {}},
    "batting": {
        "name": "Batting paradise",
        "modifiers": {"wicket": 0.8, "dot": 0.85, "four": 1.2, "six": 1.2},
    },
    "green": {
        "name": "Green seamer",
        "modifiers": {"wicket": 1.3, "dot": 1.15, "four": 0.85, "six": 0.85},
    },
    "spin": {
        "name": "Turning track",
        "modifiers": {"wicket": 1.2, "dot": 1.15, "two": 1.05, "four": 0.9, "six": 0.8},
    },
}

# One-day (50-over) pacing. The base outcome weights are tuned for T20, so longer
# innings get fewer wickets and boundaries and more singles (about 260 on average).
ODI_MODIFIERS = {"wicket": 0.62, "dot": 1.3, "one": 1.15, "two": 1.1, "four": 0.5, "six": 0.27}

# ---------------------------------------------------------------------------
# Player roles (used by the XI selector for both International and IPL squads)
#   BAT  = specialist batter      AR = all-rounder
#   BOWL = specialist bowler      WK = wicketkeeper
# Roles are starter assignments, keyed by player name; edit them freely.
# Anyone not listed here is treated as a batter.
# ---------------------------------------------------------------------------
ROLE_CODES = ("BAT", "AR", "BOWL", "WK")

ROLES = {
    # --- India ---
    "Shreyas Iyer": "BAT", "Tilak Varma": "BAT", "Abhishek Sharma": "AR",
    "Vaibhav Sooryavanshi": "BAT", "Ishan Kishan": "WK", "Sanju Samson": "WK",
    "Rinku Singh": "BAT", "Shivam Dube": "AR", "Axar Patel": "AR",
    "Washington Sundar": "AR", "Nitish Kumar Reddy": "AR", "Kuldeep Yadav": "BOWL",
    "Ravi Bishnoi": "BOWL", "Arshdeep Singh": "BOWL", "Prince Yadav": "BOWL",
    "Mayank Yadav": "BOWL",
    # --- Australia ---
    "Mitchell Marsh": "AR", "Xavier Bartlett": "BOWL", "Mahli Beardman": "BOWL",
    "Nikhil Chaudhary": "AR", "Tim David": "BAT", "Joel Davies": "BAT",
    "Jack Edwards": "AR", "Nathan Ellis": "BOWL", "Jake Fraser-McGurk": "BAT",
    "Sam Harper": "WK", "Spencer Johnson": "BOWL", "Mitchell Owen": "AR",
    "Lachlan Shaw": "BAT", "Adam Zampa": "BOWL",
    # --- England ---
    "Harry Brook": "BAT", "Tom Banton": "WK", "James Coles": "AR",
    "Jordan Cox": "WK", "Henry Crocombe": "BOWL", "Sam Curran": "AR",
    "Liam Dawson": "AR", "Aneurin Donald": "BAT", "Eddie Jack": "BOWL",
    "Will Jacks": "AR", "Jamie Overton": "AR", "Adil Rashid": "BOWL",
    "Thomas Rew": "WK", "Phil Salt": "WK", "Luke Wood": "BOWL",
    # --- Pakistan ---
    "Sahibzada Farhan": "BAT", "Abdul Samad": "BAT", "Fakhar Zaman": "BAT",
    "Hasan Nawaz": "BAT", "Khawaja Nafay": "WK", "Arafat Minhas": "AR",
    "Maaz Sadaqat": "BAT", "Mohammad Imran": "BOWL", "Saim Ayub": "AR",
    "Shadab Khan": "AR", "Abrar Ahmed": "BOWL", "Naseem Shah": "BOWL",
    "Razaullah": "BOWL", "Salman Mirza": "BOWL", "Sufyan Moqim": "BOWL",
    # --- New Zealand ---
    "Mitchell Santner": "AR", "Finn Allen": "BAT", "Mark Chapman": "BAT",
    "Devon Conway": "WK", "Jacob Duffy": "BOWL", "Lockie Ferguson": "BOWL",
    "Matt Henry": "BOWL", "Kyle Jamieson": "BOWL", "Cole McConchie": "AR",
    "Daryl Mitchell": "AR", "James Neesham": "AR", "Glenn Phillips": "BAT",
    "Rachin Ravindra": "AR", "Tim Seifert": "WK", "Ish Sodhi": "BOWL",
    # --- South Africa ---
    "Aiden Markram": "BAT", "Corbin Bosch": "AR", "Dewald Brevis": "BAT",
    "Quinton de Kock": "WK", "Marco Jansen": "AR", "George Linde": "AR",
    "Keshav Maharaj": "BOWL", "Kwena Maphaka": "BOWL", "David Miller": "BAT",
    "Lungi Ngidi": "BOWL", "Anrich Nortje": "BOWL", "Kagiso Rabada": "BOWL",
    "Ryan Rickelton": "WK", "Jason Smith": "AR", "Tristan Stubbs": "BAT",
    # --- Sri Lanka ---
    "Kusal Mendis": "WK", "Kamil Mishara": "BAT", "Sineth Jayawardena": "AR",
    "Lahiru Udara": "BAT", "Sahan Arachchige": "AR", "Kamindu Mendis": "AR",
    "Dasun Shanaka": "AR", "Chamindu Wickramasinghe": "AR",
    "Dushmantha Chameera": "BOWL", "Binura Fernando": "BOWL",
    "Eshan Malinga": "BOWL", "Maheesh Theekshana": "BOWL", "Nuwan Thushara": "BOWL",
    "Vijayakanth Viyaskanth": "BOWL", "Dunith Wellalage": "AR",
    # --- West Indies ---
    "Nicholas Pooran": "WK", "Shai Hope": "WK", "Andre Russell": "AR",
    "Jason Holder": "AR", "Rovman Powell": "BAT", "Shimron Hetmyer": "BAT",
    "Alzarri Joseph": "BOWL", "Akeal Hosein": "BOWL", "Brandon King": "BAT",
    "Romario Shepherd": "AR", "Kyle Mayers": "AR", "Evin Lewis": "BAT",
    "Gudakesh Motie": "BOWL", "Johnson Charles": "WK", "Obed McCoy": "BOWL",
    # --- Bangladesh ---
    "Litton Das": "WK", "Nurul Hasan": "WK", "Parvez Hossain Emon": "BAT",
    "Tanzid Hasan": "BAT", "Towhid Hridoy": "BAT", "Mahedi Hasan": "AR",
    "Nasum Ahmed": "BOWL", "Rishad Hossain": "AR", "Saif Hassan": "BAT",
    "Shamim Hossain": "AR", "Abdul Gaffar Saqlain": "AR", "Mustafizur Rahman": "BOWL",
    "Nahid Rana": "BOWL", "Shoriful Islam": "BOWL", "Taskin Ahmed": "BOWL",
    # --- Afghanistan ---
    "Rashid Khan": "AR", "Noor Ahmad": "BOWL", "Abdullah Ahmadzai": "BAT",
    "Sediqullah Atal": "BAT", "Fazalhaq Farooqi": "BOWL", "Rahmanullah Gurbaz": "WK",
    "Naveen-ul-Haq": "BOWL", "Mohammad Ishaq": "WK", "Shahidullah Kamal": "BAT",
    "Mohammad Nabi": "AR", "Gulbadin Naib": "AR", "Azmatullah Omarzai": "AR",
    "Mujeeb Ur Rahman": "BOWL", "Darwish Rasooli": "AR", "Ibrahim Zadran": "BAT",
    # --- IPL: Mumbai Indians ---
    "Rohit Sharma": "BAT", "Suryakumar Yadav": "BAT", "Hardik Pandya": "AR",
    "Gerald Coetzee": "BOWL", "Jasprit Bumrah": "BOWL", "Naman Dhir": "AR",
    "Piyush Chawla": "BOWL", "Akash Madhwal": "BOWL", "Arjun Tendulkar": "AR",
    # --- IPL: Chennai Super Kings ---
    "Ruturaj Gaikwad": "BAT", "Ravindra Jadeja": "AR", "MS Dhoni": "WK",
    "Matheesha Pathirana": "BOWL", "Deepak Chahar": "BOWL",
    "Ravichandran Ashwin": "AR", "Ajinkya Rahane": "BAT", "Shardul Thakur": "AR",
    "Anshul Kamboj": "BOWL", "Sameer Rizvi": "BAT", "Moeen Ali": "AR",
    # --- IPL: Royal Challengers Bengaluru ---
    "Virat Kohli": "BAT", "Faf du Plessis": "BAT", "Rajat Patidar": "BAT",
    "Glenn Maxwell": "AR", "Cameron Green": "AR", "Dinesh Karthik": "WK",
    "Mohammed Siraj": "BOWL", "Yash Dayal": "BOWL", "Karn Sharma": "BOWL",
    "Swapnil Singh": "AR", "Reece Topley": "BOWL", "Mahipal Lomror": "AR",
    "Saurav Chauhan": "BAT", "Vijaykumar Vyshak": "BOWL",
    # --- IPL: Kolkata Knight Riders ---
    "Sunil Narine": "AR", "Venkatesh Iyer": "AR", "Mitchell Starc": "BOWL",
    "Harshit Rana": "BOWL", "Varun Chakravarthy": "BOWL", "Ramandeep Singh": "AR",
    "Nitish Rana": "BAT", "Angkrish Raghuvanshi": "BAT", "Suyash Sharma": "BOWL",
    "Vaibhav Arora": "BOWL",
    # --- IPL: Rajasthan Royals ---
    "Yashasvi Jaiswal": "BAT", "Riyan Parag": "AR", "Dhruv Jurel": "WK",
    "Jos Buttler": "WK", "Trent Boult": "BOWL", "Yuzvendra Chahal": "BOWL",
    "Sandeep Sharma": "BOWL", "Tanush Kotian": "AR", "Nandre Burger": "BOWL",
    "Donovan Ferreira": "WK",
    # --- IPL: Sunrisers Hyderabad ---
    "Pat Cummins": "BOWL", "Travis Head": "BAT", "Heinrich Klaasen": "WK",
    "Bhuvneshwar Kumar": "BOWL", "T Natarajan": "BOWL", "Rahul Chahar": "BOWL",
    "Mayank Agarwal": "BAT", "Sanvir Singh": "AR",
    # --- IPL: Delhi Capitals ---
    "Rishabh Pant": "WK", "David Warner": "BAT", "Prithvi Shaw": "BAT",
    "Mukesh Kumar": "BOWL", "Khaleel Ahmed": "BOWL", "Ishant Sharma": "BOWL",
    "Abishek Porel": "WK", "Ricky Bhui": "BAT", "Yash Dhull": "BAT",
    # --- IPL: Gujarat Titans ---
    "Shubman Gill": "BAT", "Sai Sudharsan": "BAT", "Rahul Tewatia": "AR",
    "Mohammed Shami": "BOWL", "Wriddhiman Saha": "WK", "Vijay Shankar": "AR",
    "Sai Kishore": "BOWL", "Joshua Little": "BOWL", "Shahrukh Khan": "BAT",
    "Mohit Sharma": "BOWL",
    # --- IPL: Lucknow Super Giants ---
    "KL Rahul": "WK", "Marcus Stoinis": "AR", "Krunal Pandya": "AR",
    "Ayush Badoni": "BAT", "Deepak Hooda": "AR", "Mohsin Khan": "BOWL",
    "Yash Thakur": "BOWL", "Devdutt Padikkal": "BAT", "Arshin Kulkarni": "AR",
    "Ashton Turner": "BAT",
    # --- IPL: Punjab Kings ---
    "Shikhar Dhawan": "BAT", "Jonny Bairstow": "WK", "Liam Livingstone": "AR",
    "Harpreet Brar": "AR", "Jitesh Sharma": "WK", "Shashank Singh": "BAT",
    "Harshal Patel": "BOWL", "Prabhsimran Singh": "WK", "Ashutosh Sharma": "BAT",
    "Sikandar Raza": "AR", "Matthew Short": "AR",
}

ROLES.update(_NEW_ROLES)


def player_role(name: str) -> str:
    """Return BAT / AR / BOWL / WK for a player (batter if unknown)."""
    return ROLES.get(name, "BAT")


# ---------------------------------------------------------------------------
# Player ratings: separate BATTING and BOWLING ratings (1-99).
# Stars have hand-set ratings below; everyone else gets a role-based rating with
# a small stable per-player variation, so no two players are exactly alike.
# They are game values, not real statistics; edit them freely.
# ---------------------------------------------------------------------------
PLAYER_RATINGS = {
    # name: (batting, bowling)
    "Virat Kohli": (93, 10), "Rohit Sharma": (89, 8), "Suryakumar Yadav": (91, 10),
    "Hardik Pandya": (80, 80), "Jasprit Bumrah": (22, 97), "MS Dhoni": (78, 5),
    "Ravindra Jadeja": (74, 86), "Ruturaj Gaikwad": (85, 5), "Jos Buttler": (88, 5),
    "Yashasvi Jaiswal": (86, 5), "Shubman Gill": (87, 5), "Rashid Khan": (62, 94),
    "Sunil Narine": (70, 91), "Andre Russell": (86, 78), "Glenn Maxwell": (84, 66),
    "Marcus Stoinis": (78, 68), "Pat Cummins": (55, 90), "Travis Head": (90, 18),
    "Heinrich Klaasen": (91, 5), "Rishabh Pant": (85, 5), "KL Rahul": (85, 5),
    "Mitchell Starc": (30, 91), "Kagiso Rabada": (28, 92), "Trent Boult": (22, 88),
    "Mohammed Shami": (20, 88), "Mohammed Siraj": (20, 85), "Yuzvendra Chahal": (15, 84),
    "Nicholas Pooran": (88, 5), "Quinton de Kock": (86, 5), "Phil Salt": (87, 5),
    "Harry Brook": (86, 20), "Aiden Markram": (80, 52), "Mitchell Marsh": (80, 62),
    "Adam Zampa": (15, 84), "Adil Rashid": (20, 82), "Ravichandran Ashwin": (52, 83),
    "Jake Fraser-McGurk": (85, 10), "Tim David": (84, 15), "Liam Livingstone": (82, 66),
    "Sam Curran": (72, 77), "Will Jacks": (80, 58), "Mitchell Santner": (55, 83),
    "Mustafizur Rahman": (20, 85), "Naseem Shah": (15, 84), "Shadab Khan": (68, 75),
    "Saim Ayub": (79, 50), "Fakhar Zaman": (81, 5), "Keshav Maharaj": (30, 81),
    "Marco Jansen": (66, 83), "Anrich Nortje": (20, 88), "Lungi Ngidi": (18, 84),
    "Matheesha Pathirana": (15, 87), "Lockie Ferguson": (15, 85),
    "Dushmantha Chameera": (20, 81), "Maheesh Theekshana": (15, 84),
    "Shimron Hetmyer": (82, 5), "Rovman Powell": (78, 10), "Jason Holder": (62, 83),
    "Akeal Hosein": (30, 79), "Alzarri Joseph": (25, 81), "Noor Ahmad": (15, 83),
    "Mujeeb Ur Rahman": (15, 81), "Rahmanullah Gurbaz": (82, 5), "Ibrahim Zadran": (78, 8),
    "Mohammad Nabi": (66, 73), "Azmatullah Omarzai": (69, 71), "Litton Das": (80, 5),
    "Taskin Ahmed": (18, 81), "Mahedi Hasan": (55, 73), "Rishad Hossain": (50, 73),
    "Daryl Mitchell": (82, 46), "Devon Conway": (84, 5), "Glenn Phillips": (82, 40),
    "Rachin Ravindra": (77, 63), "James Neesham": (75, 66), "Finn Allen": (84, 5),
    "Matt Henry": (20, 85), "Harpreet Brar": (45, 71), "Harshal Patel": (30, 83),
    "Arshdeep Singh": (25, 87), "Bhuvneshwar Kumar": (30, 85), "T Natarajan": (12, 84),
    "Varun Chakravarthy": (10, 87), "Harshit Rana": (25, 79), "Axar Patel": (72, 81),
    "Washington Sundar": (66, 77), "Kuldeep Yadav": (28, 89), "Ravi Bishnoi": (22, 83),
    "Venkatesh Iyer": (77, 53), "Ramandeep Singh": (66, 51), "Rahul Tewatia": (73, 56),
    "Sai Sudharsan": (84, 5), "Devdutt Padikkal": (79, 5), "Ayush Badoni": (74, 15),
    "Krunal Pandya": (62, 73), "Deepak Hooda": (68, 53), "Moeen Ali": (75, 67),
    "Shardul Thakur": (50, 77), "Deepak Chahar": (30, 81), "Ajinkya Rahane": (77, 5),
    "Dinesh Karthik": (77, 3), "Rajat Patidar": (80, 3), "Faf du Plessis": (83, 5),
    "Cameron Green": (75, 73), "Reece Topley": (15, 79), "Yash Dayal": (15, 77),
    "Shreyas Iyer": (85, 10), "Tilak Varma": (84, 36), "Abhishek Sharma": (87, 49),
    "Shivam Dube": (81, 51), "Nitish Kumar Reddy": (74, 63), "Sanju Samson": (85, 5),
    "Rinku Singh": (84, 10), "Ishan Kishan": (81, 5), "Mayank Yadav": (20, 85),
    "Kyle Jamieson": (45, 83), "Corbin Bosch": (55, 76), "David Miller": (84, 5),
    "Tristan Stubbs": (80, 12), "Dewald Brevis": (79, 25), "Nathan Ellis": (20, 82),
    "Spencer Johnson": (15, 81), "Naveen-ul-Haq": (18, 80), "Fazalhaq Farooqi": (14, 81),
}

# Ratings for players added with the 2027 squad refresh (game values, not real stats).
PLAYER_RATINGS.update({
    "Steve Smith": (86, 12), "David Warner": (85, 5), "Ben Stokes": (80, 78),
    "Jonny Bairstow": (82, 5), "Michael Bracewell": (74, 70), "Ashton Turner": (80, 5),
    "Zak Crawley": (80, 5), "Marnus Labuschagne": (74, 15), "Usman Khawaja": (80, 5),
    "Alex Carey": (79, 5), "Matt Short": (83, 52), "Mark Chapman": (82, 10),
    "Josh Inglis": (84, 5), "Jofra Archer": (28, 89), "Prasidh Krishna": (15, 83),
    "Josh Hazlewood": (20, 90), "Avesh Khan": (18, 82), "Nitish Rana": (77, 8),
    "Vaibhav Sooryavanshi": (82, 5), "Lhuan-dre Pretorius": (79, 5),
    "Sam Konstas": (76, 5), "Matthew Kuhnemann": (15, 80), "Haris Rauf": (15, 84),
    "Craig Overton": (30, 78), "Jamie Overton": (66, 78), "Shadab Khan": (68, 75),
    "Jhye Richardson": (15, 84), "Lance Morris": (12, 83), "Joel Paris": (15, 80),
    "Chris Jordan": (45, 79), "Sean Abbott": (50, 78), "Jack Edwards": (72, 70),
    "Shai Hope": (80, 5), "Tom Curran": (45, 77), "Will Sutherland": (70, 72),
    "Mitchell Owen": (80, 40), "Beau Webster": (72, 62), "Finn Allen": (84, 5),
    "Dan Lawrence": (72, 30), "Rahul Tripathi": (74, 5), "Manish Pandey": (72, 3),
    "Shamar Joseph": (18, 82), "Brydon Carse": (50, 78), "Shimron Hetmyer": (82, 5),
    "Sam Billings": (77, 5), "Trent Boult": (22, 88), "Lockie Ferguson": (15, 85),
})

_ROLE_BASE_RATINGS = {
    "BAT": (72, 15),
    "WK": (72, 8),
    "AR": (68, 62),
    "BOWL": (28, 70),
}


def _stable_jitter(salt: str, name: str, spread: int) -> int:
    """Deterministic per-player variation (crc32, so it never changes between runs)."""
    return zlib.crc32(f"{salt}:{name}".encode("utf-8")) % (2 * spread + 1) - spread


def player_ratings(name: str) -> tuple[int, int]:
    """Return (batting_rating, bowling_rating), each between 1 and 99."""
    if name in PLAYER_RATINGS:
        return PLAYER_RATINGS[name]
    bat_base, bowl_base = _ROLE_BASE_RATINGS[player_role(name)]
    bat = bat_base + _stable_jitter("bat", name, 6)
    bowl = bowl_base + _stable_jitter("bowl", name, 6)
    return max(1, min(99, bat)), max(1, min(99, bowl))


def bat_rating(name: str) -> int:
    return player_ratings(name)[0]


def bowl_rating(name: str) -> int:
    return player_ratings(name)[1]
