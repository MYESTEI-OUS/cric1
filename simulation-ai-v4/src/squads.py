"""2027-season squads: IPL 2027 (after the 16 Dec 2026 auction) and BBL|16 (2026-27).

Each player is written as "Name:R" where R is B (batter), A (all-rounder),
L (bowler) or W (wicketkeeper). IPL roles follow the official squad lists; BBL
roles and every rating are game values and can be edited freely.
Squads change during a season, so treat these as a snapshot (December 2026).
"""

from __future__ import annotations

ROLE_FROM_CODE = {"B": "BAT", "A": "AR", "L": "BOWL", "W": "WK"}

IPL_2027 = {
    "mumbai_indians": ("Mumbai Indians", "🏆", """
Arshdeep Singh:L Ashwani Kumar:L Corbin Bosch:A Jasprit Bumrah:L Mitchell Santner:A Naman Dhir:A
Quinton de Kock:W Raghu Sharma:L Raj Angad Bawa:A Rohit Sharma:B Ryan Rickelton:W Shardul Thakur:A
Sherfane Rutherford:B Suryakumar Yadav:B Tilak Varma:B Will Jacks:A Matheesha Pathirana:L Rahul Kumar:B
Jhathavedh Subramanyan:L Divyansh Joshi:A Krish Bhagat:B SDNV Prasad:W Navpreet Singh:L Kartik Yadav:A"""),
    "chennai_super_kings": ("Chennai Super Kings", "🏆", """
Akeal Hosein:L Anshul Kamboj:A Ayush Mhatre:B Dewald Brevis:B Gurjapneet Singh:L Jack Edwards:A
Jamie Overton:A Kartik Sharma:W Mukesh Choudhary:L Noor Ahmad:L Rahul Chahar:L Ramakrishna Ghosh:A
Ruturaj Gaikwad:B Sanju Samson:W Sarfaraz Khan:B Shivam Dube:A Shreyas Gopal:L Urvil Patel:W
Nathan Smith:L Avesh Khan:L Tushar Deshpande:L Nitish Rana:B Prashant Veer:B Samant Jakhar:A Daksh Kamra:B"""),
    "royal_challengers_bengaluru": ("Royal Challengers Bengaluru", "🏆", """
Abhinandan Singh:L Bhuvneshwar Kumar:L Devdutt Padikkal:B Jacob Duffy:L Jitesh Sharma:W Jordan Cox:B
Josh Hazlewood:L Kanishk Chouhan:A Krunal Pandya:A Nuwan Thushara:L Phil Salt:W Rajat Patidar:B
Rasikh Dar:L Romario Shepherd:A Suyash Sharma:L Tim David:A Venkatesh Iyer:A Vicky Ostwal:A
Virat Kohli:B Yash Dayal:L Shahrukh Khan:B Manvanth Kumar:A Pratyush Kumar:L Badal Rawat:L Tom Curran:A"""),
    "kolkata_knight_riders": ("Kolkata Knight Riders", "🏆", """
Angkrish Raghuvanshi:B Anukul Roy:A Cameron Green:A Finn Allen:W Harshit Rana:L Kartik Tyagi:L
Manish Pandey:B Prashant Solanki:L Ramandeep Singh:A Rinku Singh:B Rovman Powell:A Sarthak Ranjan:A
Saurabh Dubey:L Sunil Narine:A Tim Seifert:W Vaibhav Arora:L Varun Chakravarthy:L Ben Stokes:A
Nehal Wadhera:B Onkar Tarmale:B Dan Lawrence:A Sairaj Patil:A Yudhvir Singh:L Rahul Tripathi:B Shamar Joseph:L"""),
    "rajasthan_royals": ("Rajasthan Royals", "🏆", """
Aman Rao Perala:B Brijesh Sharma:L Dasun Shanaka:A Dhruv Jurel:W Donovan Ferreira:W Jofra Archer:L
Lhuan-dre Pretorius:B Manimaran Siddharth:L Mohammed Shami:L Nandre Burger:L Ravi Bishnoi:L Ravindra Jadeja:A
Riyan Parag:A Sandeep Sharma:L Shubham Dubey:B Sushant Mishra:L Vaibhav Sooryavanshi:B Yash Raj Punja:L
Yashasvi Jaiswal:B Vikalp Tiwari:A Nahid Rana:L Pukhraj Mann:B James Coles:A Kodimela Himateja:B JJ Basson:L"""),
    "sunrisers_hyderabad": ("Sunrisers Hyderabad", "🏆", """
Abhishek Sharma:A Aniket Verma:B Brydon Carse:A Eshan Malinga:L Harsh Dubey:A Heinrich Klaasen:W
Ishan Kishan:W Khaleel Ahmed:L Krains Fuletra:L Nathan Ellis:L Nitish Kumar Reddy:A Pat Cummins:L
Praful Hinge:L Sakib Hussain:L Salil Arora:W Shivang Kumar:A Smaran Ravichandran:B T Natarajan:L
Shai Hope:W Shimron Hetmyer:B Bailapudi Yeswanth:L Abhilash Shetty:L Rachin Ravindra:B Abishek Porel:B Ravi Singh:L"""),
    "delhi_capitals": ("Delhi Capitals", "🏆", """
Ashutosh Sharma:B Auqib Dar:A Axar Patel:A David Miller:B KL Rahul:W Kyle Jamieson:L Lungi Ngidi:L
Madhav Tiwari:A Mukesh Kumar:L Prithvi Shaw:B Rishabh Pant:W Sameer Rizvi:B Tripurana Vijay:A
Tristan Stubbs:B Vipraj Nigam:A Zeeshan Ansari:L Jaydev Unadkat:L Sukhdeep Singh Bajwa:A Sonny Baker:L
Mahli Beardman:L Paul Walter:B Ashwin Hebbar:B Aryaman Singh:A Sahil Parakh:B Vivek Shelar:L"""),
    "gujarat_titans": ("Gujarat Titans", "🏆", """
Anuj Rawat:W Ashok Sharma:L Glenn Phillips:A Suryansh Shedge:A Harshal Patel:A Jason Holder:A
Jayant Yadav:L Jos Buttler:W Kagiso Rabada:L Kumar Kushagra:W Manav Suthar:L Mohammed Siraj:L
Arshad Khan:L Nishant Sindhu:A Prasidh Krishna:L Sai Kishore:L Rahul Tewatia:A Rashid Khan:L
Sai Sudharsan:B Shubman Gill:B Tom Banton:W Washington Sundar:A Anrich Nortje:L Md Kounain Quraishi:A Yash Rathod:A"""),
    "lucknow_super_giants": ("Lucknow Super Giants", "🏆", """
Abdul Samad:B Aiden Markram:B Akash Singh:L Akshat Raghuwanshi:B Arjun Tendulkar:L Arshin Kulkarni:A
Ayush Badoni:A Digvesh Rathi:L Josh Inglis:W Kuldeep Yadav:L Mayank Yadav:L Mohsin Khan:L
Mukul Choudhary:W Nicholas Pooran:W Prince Yadav:L Sam Curran:A Shahbaz Ahmed:A Deepak Chahar:L
Uday Saharan:B Siddharth Joon:W Rohan Rana:B Emanjot Singh:A Raj Limbani:L Spencer Johnson:L Dushmantha Chameera:L"""),
    "punjab_kings": ("Punjab Kings", "🏆", """
Azmatullah Omarzai:A Ben Dwarshuis:A Cooper Connolly:A Hardik Pandya:A Harnoor Pannu:B Harpreet Brar:A
Marcus Stoinis:A Musheer Khan:A Prabhsimran Singh:W Priyansh Arya:B Shashank Singh:B Shreyas Iyer:B
Gurnoor Singh Brar:L Vishnu Vinod:W Vyshak Vijaykumar:L Xavier Bartlett:L Yash Thakur:L Yuzvendra Chahal:L
Akash Deep:L Trent Boult:L Tejasvi Dahiya:W Kartik Chadha:L Nikhil Chaudhary:A Richard Gleeson:L Aman Khan:B"""),
}

BBL_2026_27 = {
    "adelaide_strikers": ("Adelaide Strikers", "🔵", """
Alex Carey:W Harjas Singh:B Mackenzie Harvey:B Thomas Kelly:B Harry Nielsen:W Jason Sangha:B
Lachlan Bangs:B Mark Chapman:B Liam Scott:A Matthew Short:A Ben Stokes:A Jerrssis Wadia:B
Haris Rauf:L Nathan McAndrew:L Mitchell Perry:L Lloyd Pope:L Tom Straker:L Henry Thornton:L"""),
    "brisbane_heat": ("Brisbane Heat", "🔥", """
Max Bryant:B Lachlan Hearne:B Bevon Jacobs:B Usman Khawaja:B Marnus Labuschagne:B Nathan McSweeney:A
Jimmy Peirson:W Matt Renshaw:B Tim Robinson:B Hugh Weibgen:B Tom Curran:A Michael Neser:A
Spencer Johnson:L Matthew Kuhnemann:L Oli Patterson:L Callum Vidler:L"""),
    "hobart_hurricanes": ("Hobart Hurricanes", "🌪️", """
Tim David:B Nick Hobson:B Shai Hope:W Ben McDermott:W Tim Ward:W Jake Weatherald:B Nikhil Chaudhary:A
Mitchell Owen:A Rishad Hossain:L Beau Webster:A Marcus Bean:L Nathan Ellis:L Iain Carlisle:L
Riley Meredith:L Will Prestwidge:L Billy Stanlake:L Adam Zampa:L"""),
    "melbourne_renegades": ("Melbourne Renegades", "🔴", """
Jonny Bairstow:W Josh Brown:B Jake Fraser-McGurk:B Caleb Jewell:B Chris Lynn:B Michael Bracewell:A
Harry Dixon:B Oliver Peake:A Tom Rogers:A Will Sutherland:A Michael Archer:L Jason Behrendorff:L
Brendan Doggett:L Sam Elliott:A Ben Manenti:A Mustafizur Rahman:L Callum Stow:L"""),
    "melbourne_stars": ("Melbourne Stars", "⭐", """
Finn Allen:W Hilton Cartwright:A Sam Harper:W Campbell Kellaway:B Blake Macdonald:A Glenn Maxwell:A
Craig Overton:L Jamie Overton:A Tom Rogers:A Marcus Stoinis:A Austin Anlezark:L Liam Hatcher:L
Todd Murphy:L Peter Siddle:L Mark Steketee:L Mitchell Swepson:L Tom Whitney:L"""),
    "perth_scorchers": ("Perth Scorchers", "🟠", """
Zak Crawley:B Aneurin Donald:B Joel Curtis:B Sam Fanning:W Mitchell Marsh:A Ashton Turner:B
Ashton Agar:A Cooper Connolly:A Aaron Hardie:A Calvin Harrison:B Will Malajczuk:L Mahli Beardman:L
Brody Couch:L Albert Esterhuysen:B Lance Morris:L Joel Paris:L Jhye Richardson:L Corey Wasley:L"""),
    "sydney_sixers": ("Sydney Sixers", "🟣", """
Oliver Davies:B Riley Kingsell:B Josh Philippe:W Tim Seifert:W Lachlan Shaw:B Jordan Silk:B
Steven Smith:B Sean Abbott:A Joel Davies:B Jack Edwards:A Hayden Kerr:A Jake Scott:A
Jafer Chohan:L Ben Dwarshuis:A Chris Jordan:A Fergus O'Neill:L Corey Rocchiccioli:L"""),
    "sydney_thunder": ("Sydney Thunder", "⚡", """
Cameron Bancroft:B Sam Billings:W Hugo Burdon:L Matthew Gilkes:W Sam Konstas:B Nic Maddinson:B
David Warner:B James Bazley:A Chris Green:A Aidan O'Connor:L William Salzmann:L Daniel Sams:A
Wes Agar:L Trent Boult:L Lockie Ferguson:L Ryan Hadley:L Harry Hoekstra:L Tanveer Sangha:L"""),
}

# Hand-set (batting, bowling) ratings for the stars of the new squads. Everyone else
# gets a role-based rating from teams.player_ratings.
STAR_RATINGS = {
    "Ben Stokes": (83, 74), "Dan Lawrence": (74, 40), "Nehal Wadhera": (74, 5), "Uday Saharan": (72, 5),
    "Sonny Baker": (15, 84), "Nahid Rana": (18, 84), "Siddharth Joon": (74, 5), "Bailapudi Yeswanth": (14, 80),
    "James Coles": (70, 55), "Matheesha Pathirana": (15, 90), "Jofra Archer": (30, 89), "Josh Hazlewood": (22, 90),
    "Josh Inglis": (82, 5), "Steven Smith": (86, 12), "David Warner": (84, 5), "Marnus Labuschagne": (78, 20),
    "Usman Khawaja": (79, 5), "Alex Carey": (77, 5), "Matthew Short": (78, 50), "Jonny Bairstow": (82, 5),
    "Zak Crawley": (78, 5), "Chris Lynn": (82, 5), "Haris Rauf": (20, 86), "Mark Chapman": (79, 12),
    "Shai Hope": (80, 5), "Sam Billings": (77, 5), "Tom Curran": (50, 76), "Craig Overton": (32, 77),
    "Matthew Kuhnemann": (20, 80), "Mitchell Swepson": (20, 78), "Ashton Agar": (48, 76), "Sean Abbott": (38, 77),
    "Josh Philippe": (77, 5), "Jhye Richardson": (20, 84), "Jason Behrendorff": (18, 82), "Peter Siddle": (18, 74),
    "Marnus Labuschagne ": (78, 20), "Sam Konstas": (74, 8), "Cameron Bancroft": (72, 3), "Aneurin Donald": (76, 10),
    "Jordan Cox": (76, 5), "Jacob Duffy": (15, 82), "Prabhsimran Singh": (78, 5), "Priyansh Arya": (79, 5),
    "Sameer Rizvi": (75, 5), "Prithvi Shaw": (76, 5), "Ryan Rickelton": (82, 5), "Ayush Mhatre": (76, 5),
    "Sarfaraz Khan": (74, 5), "Angkrish Raghuvanshi": (76, 5), "Aniket Verma": (72, 5), "Cooper Connolly": (68, 58),
    "Tim Seifert": (80, 5), "Lhuan-dre Pretorius": (76, 5), "Dhruv Jurel": (77, 5), "Jitesh Sharma": (76, 5),
    "Shreyas Iyer": (85, 10), "Hardik Pandya": (80, 80), "Mohammed Shami": (20, 88),
}

STAR_RATINGS = {name.strip(): value for name, value in STAR_RATINGS.items()}


def parse_squad(raw: str) -> tuple[list[str], dict[str, str]]:
    """Turn the compact "Name:R Name:R" text into (player list, {name: role})."""
    players: list[str] = []
    roles: dict[str, str] = {}
    # Names contain spaces, so split on the role marker instead of on whitespace.
    tokens = raw.replace("\n", " ").split(":")
    carry = tokens[0].strip()
    for token in tokens[1:]:
        code, _, rest = token.strip().partition(" ")
        players.append(carry)
        roles[carry] = ROLE_FROM_CODE[code]
        carry = rest.strip()
    return players, roles


def build_league(table: dict, league: str) -> tuple[dict, dict]:
    teams: dict = {}
    roles: dict = {}
    for key, (name, logo, raw) in table.items():
        players, squad_roles = parse_squad(raw)
        if len(set(players)) != len(players):
            raise ValueError(f"Duplicate player in {name}")
        teams[key] = {"name": name, "league": league, "logo": logo, "players": players}
        roles.update(squad_roles)
    return teams, roles
