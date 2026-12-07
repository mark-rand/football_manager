"""Static game data and constants (from the 1982 original)."""

PLAYER_NAMES = [
    "P.Parkes", "D.Watson", "P.Neal", "A.Martin", "K.Sansom", "M.Mills",
    "R.Osman", "S.Foster", "B.Robson", "G.Hoddle", "G.Rix", "S.Hunt",
    "G.Owen", "R.Moses", "B.Talbot", "S.McCall", "C.Regis", "P.Withe",
    "T.Morley", "P.Barnes", "E.Gates", "K.Reeves", "K.Keegan", "G.Shaw",
]

TEAM_NAMES = [
    # Division 1
    "Arsenal", "Aston V.", "Brighton", "Coventry", "Everton", "Ipswich",
    "Liverpool", "Luton", "Man.City", "Man.Utd", "Norwich", "Notts.F.",
    "Swansea", "Spurs", "Watford", "West Ham",
    # Division 2
    "Blackburn", "Bolton", "Cambridge", "Charlton", "Chelsea", "Crystal P.",
    "Derby Co.", "Fulham", "Grimsby", "Leeds", "Middlesbro", "Newcastle",
    "Oldham", "Q.P.R.", "Rotherham", "Sheff.Wed",
    # Division 3
    "Bradford", "Brentford", "Bristol R.", "Cardiff", "Doncaster", "Exeter",
    "Lincoln", "Millwall", "Newport", "Orient", "Oxford", "Plymouth",
    "Preston", "Reading", "Southend", "Walsall",
    # Division 4
    "Blackpool", "Bury", "Colchester", "Crewe", "Darlington", "Halifax",
    "Hartlepool", "Hereford", "Hull", "Mansfield", "Port Vale", "Rochdale",
    "Scunthorpe", "Stockport", "Torquay", "York City",
]

LEVEL_NAMES = [
    "Beginner", "Novice", "Average", "Good",
    "Expert", "Super Expert", "Genius",
]

STAT_NAMES = ["Energy", "Morale", "Defence", "Midfield", "Attack"]
POSITION_NAMES = ["Defence", "Midfield", "Attack"]
POSITION_CODES = ["D", "M", "A"]

TEAMS_PER_DIVISION = 16
DIVISIONS = 4
SQUAD_POOL = 24          # players that exist in the game world
PLAYERS_PER_POSITION = 8
MAX_SQUAD = 16           # F.A. rules
TEAM_SIZE = 11
LEAGUE_OPPONENTS = 15
CREDIT_PER_DIVISION_FACTOR = 250_000

# Player status codes
OUT = 0        # not in your squad
AVAILABLE = 1  # in squad, not picked
PICKED = 2     # picked to play
INJURED = 3    # injured

STATUS_CHARS = {OUT: " ", AVAILABLE: " ", PICKED: "p", INJURED: "i"}
