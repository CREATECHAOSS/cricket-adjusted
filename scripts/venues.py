"""City (or venue) -> country, for home / away / neutral. 'West Indies' covers the Caribbean host nations.
IPL franchises -> home city, for IPL home / away."""
WI = ['Antigua', 'Barbados', 'Basseterre', 'Bridgetown', 'Dominica', 'Grenada', 'Gros Islet', 'Guyana', 'Jamaica', 'Kingston',
      'Kingstown', 'North Sound', 'Port of Spain', 'Providence', 'Roseau', "St George's", "St John's", 'St Kitts', 'St Lucia',
      'St Vincent', 'Tarouba', 'Trinidad']
C = {
    'Australia': ['Adelaide', 'Adelaide Oval', 'Brisbane', 'Cairns', 'Canberra', 'Carrara', 'Darwin', 'Geelong', 'Hobart', 'Mackay',
                  'Melbourne', 'Melbourne Cricket Ground', 'Metricon Stadium, Carrara', 'Perth', 'Perth Stadium', 'Sydney',
                  'Sydney Cricket Ground', 'Townsville'],
    'England': ['Birmingham', 'Bristol', 'Canterbury', 'Cardiff', 'Chelmsford', 'Chester-le-Street', 'Leeds', 'London', 'Manchester',
                'Nottingham', 'Southampton', 'Taunton'],
    'India': ['Ahmedabad', 'Bangalore', 'Bengaluru', 'Chandigarh', 'Chennai', 'Cuttack', 'Delhi', 'Dharamsala', 'Dharmasala', 'Faridabad',
              'Guwahati', 'Gwalior', 'Hyderabad', 'Indore', 'Jaipur', 'Jamshedpur', 'Kanpur', 'Kochi', 'Kolkata', 'Lucknow', 'Margao',
              'Mohali', 'Mumbai', 'Nagpur', 'Navi Mumbai', 'New Chandigarh', 'Pune', 'Raipur', 'Rajkot', 'Ranchi', 'Thiruvananthapuram',
              'Vadodara', 'Visakhapatnam'],
    'Pakistan': ['Faisalabad', 'Karachi', 'Lahore', 'Multan', 'Multan Cricket Stadium', 'Peshawar', 'Rawalpindi', 'Rawalpindi Cricket Stadium',
                 'Sheikhupura Stadium', 'Sind'],
    'Sri Lanka': ['Colombo', 'Dambulla', 'Galle', 'Galle International Stadium', 'Hambantota', 'Kandy', 'Pallekele',
                  'Pallekele International Cricket Stadium', 'Rangiri Dambulla International Stadium'],
    'Bangladesh': ['Bir Shrestha Shahid Ruhul Amin Stadium, Chittagong', 'Bogra', 'Chattogram', 'Chittagong', 'Dhaka', 'Fatullah', 'Khulna',
                   'Mirpur', 'Sylhet', 'Sylhet International Cricket Stadium'],
    'New Zealand': ['Auckland', 'Christchurch', 'Dunedin', 'Hamilton', 'Lincoln', 'Mount Maunganui', 'Napier', 'Nelson', 'Queenstown',
                    'Queenstown Events Centre', 'Wellington', 'Whangarei'],
    'South Africa': ['Benoni', 'Bloemfontein', 'Cape Town', 'Centurion', 'Durban', 'East London', 'Gqeberha', 'Johannesburg', 'Kimberley',
                     'Paarl', 'Pietermaritzburg', 'Port Elizabeth', 'Potchefstroom', 'KuGompo City'],
    'Zimbabwe': ['Bulawayo', 'Bulawayo Athletic Club', 'Harare', 'Harare Sports Club'],
    'West Indies': WI,
    'Ireland': ['Belfast', 'Bready', 'Derry', 'Dublin', 'Londonderry'],
    'Scotland': ['Aberdeen', 'Ayr', 'Dundee', 'Edinburgh', 'Glasgow'],
    'UAE': ['Abu Dhabi', 'Dubai', 'Dubai International Cricket Stadium', 'Sharjah', 'Sharjah Cricket Stadium'],
    'USA': ['Coolidge', 'Dallas', 'Houston', 'Lauderhill', 'New York', 'Pearland'],
    'Canada': ['King City', 'Toronto'],
    'Netherlands': ['Amstelveen', 'Deventer', 'Rotterdam', 'The Hague', 'Utrecht'],
    'Afghanistan': [], 'Oman': ['Al Amarat'], 'Kenya': ['Nairobi', 'Mombasa Sports Club Ground'], 'Malaysia': ['Bangi', 'Kuala Lumpur'],
    'Nepal': ['Kathmandu', 'Kirtipur'], 'Qatar': ['Doha'], 'China': ['Hangzhou'], 'Hong Kong': ['Hong Kong', 'Mong Kok'],
}
CITY_COUNTRY = {city: c for c, cities in C.items() for city in cities}

IPL_HOME = {  # franchise -> home city/cities (cricsheet names)
    'Chennai Super Kings': ['Chennai'], 'Mumbai Indians': ['Mumbai'], 'Royal Challengers Bangalore': ['Bangalore', 'Bengaluru'],
    'Royal Challengers Bengaluru': ['Bangalore', 'Bengaluru'], 'Kolkata Knight Riders': ['Kolkata'], 'Delhi Daredevils': ['Delhi'],
    'Delhi Capitals': ['Delhi'], 'Rajasthan Royals': ['Jaipur'], 'Kings XI Punjab': ['Chandigarh', 'Mohali', 'Dharamsala', 'Dharmasala'],
    'Punjab Kings': ['Chandigarh', 'Mohali', 'New Chandigarh', 'Dharamsala', 'Dharmasala'], 'Sunrisers Hyderabad': ['Hyderabad'],
    'Deccan Chargers': ['Hyderabad'], 'Gujarat Titans': ['Ahmedabad'], 'Lucknow Super Giants': ['Lucknow'], 'Gujarat Lions': ['Rajkot'],
    'Pune Warriors': ['Pune'], 'Rising Pune Supergiant': ['Pune'], 'Rising Pune Supergiants': ['Pune'], 'Kochi Tuskers Kerala': ['Kochi'],
}
TEAM_COUNTRY = {t: t for t in ['Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan',
                                'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe']}
TEAM_COUNTRY['ICC World XI'] = None


def venue_side(fmt, team, opp, place):
    """'home', 'away' or 'neutral' for a team playing opp at a place."""
    if fmt == 'IPL':
        if place in IPL_HOME.get(team, []):
            return 'home'
        if place in IPL_HOME.get(opp, []):
            return 'away'
        return 'neutral'
    c = CITY_COUNTRY.get(place)
    if c is None:
        return 'neutral'
    if c == TEAM_COUNTRY.get(team):
        return 'home'
    if c == TEAM_COUNTRY.get(opp):
        return 'away'
    return 'neutral'


def event_kind(fmt, event):
    e = (event or '').lower()
    if fmt == 'IPL':
        return 'IPL'
    if any(k in e for k in ['world cup', 'champions trophy', 'world twenty20', 'world t20', 'world test championship final', 'icc ']):
        return 'ICC event'
    if ' tour of ' in e or e == '':
        return 'Bilateral'
    return 'Other tournament'
