#import microcontroller
from font_large import font_large
from font_small import font_small
from font_mini import font_mini
# Cyrillic letters are part of the fonts (they used to be a downloadable "skin").
try:
    import font_cyrillic
    font_large.update(font_cyrillic.large); font_small.update(font_cyrillic.small); font_mini.update(font_cyrillic.mini)
    del font_cyrillic.large, font_cyrillic.small, font_cyrillic.mini
except Exception as e: print("Cyrillic letters not loaded:", e)
# Vehicle icons for the list (setting "list_icons"), one set per list font. Each picture is as
# high as a capital letter of its font ('#' lit). It becomes a glyph of that font, keyed by a
# private-use character (LIST_ICONS): an empty column, the picture centred in w columns, and an
# empty column (the line ID that follows starts with one of its own).
LIST_ICONS = {"TRAIN": "\ue000", "METRO": "\ue001", "TRAM": "\ue002", "BUS": "\ue003", "SHIP": "\ue004"}
_LIST_ICON_ART = (
    (font_mini, 6, 7, {      # mini: 5 px high
        "TRAIN": [".###.", "#...#", "#####", ".###.", "#.#.#"],
        "METRO": ["..###..", ".#...#.", "#.###.#", "#.#.#.#", "#.###.#"],
        "TRAM":  ["..#..", ".###.", "#...#", "#####", ".#.#."],
        "BUS":   ["#####", "#...#", "#####", "#.#.#", "#...#"],
        "SHIP":  ["...#...", "..###..", "#######", ".#####.", "..###.."]}),
    (font_small, 8, 9, {     # small: 7 px high
        "TRAIN": ["..#####..", ".#.....#.", ".#.....#.", ".#######.", ".#.###.#.", "..#####..", "#.#.#.#.#"],
        "METRO": ["..#####..", ".#.....#.", "#..###..#", "#.#...#.#", "#.#####.#", "#.#.#.#.#", "#.#####.#"],
        "TRAM":  ["...###...", "....#....", "..#####..", ".#.....#.", ".#.....#.", ".#.###.#.", "..#####.."],
        "BUS":   [".#######.", ".#.....#.", ".#.....#.", ".#######.", ".#.###.#.", ".#######.", ".##...##."],
        "SHIP":  ["....#....", "...###...", ".#######.", ".#.#.#.#.", "#########", ".#######.", "..#####.."]}),
    (font_large, 14, 13, {   # large: 10 px high, 2 px strokes
        "TRAIN": ["..#######..", ".#########.", "##.......##", "##.......##", "###########", "###########", "##.#####.##", ".#########.", "...........", "#.#.#.#.#.#"],
        "METRO": ["...#######...", ".###.....###.", "##..#####..##", "##.##...##.##", "##.##...##.##", "##.#######.##", "##.##.#.##.##", "##.#######.##", "##..#...#..##", "##.........##"],
        "TRAM":  ["###########", "....#.#....", ".....#.....", ".#########.", "##.......##", "##.......##", "###########", "##.#####.##", "###########", ".##.....##."],
        "BUS":   ["###########", "###########", "##.......##", "##.......##", "##.......##", "###########", "##.#####.##", "###########", "###.....###", "###.....###"],
        "SHIP":  ["......#......", ".....###.....", ".....###.....", "..#########..", "..#.#.#.#.#..", "..#########..", "#############", ".###########.", "..#########..", "...#######..."]}),
)
def _make_list_icons():
    for font, rows, w, art in _LIST_ICON_ART:
        for mode, pic in art.items():
            pad = (w - len(pic[0])) // 2
            g = [w + 2]
            for r in range(rows):
                line = "." * pad + (pic[r] if r < len(pic) else "")
                line = line + "." * (w - len(line))
                g.append(int(line.replace(".", "0").replace("#", "1") + "00", 2))
            font[LIST_ICONS[mode]] = g
try: _make_list_icons()
except Exception as e: print("List icons not made:", e)
del _LIST_ICON_ART, _make_list_icons
station_names_dict = {
          'Hässelby strand': 'Hässelby str.', 
          'Skärmarbrink': 'Skärmarbr.',
          'Sankt Eriksplan': 'St. Eriksplan',
          'Hammarbyhöjden': 'Hammarbyh.',
          'Danderyds sjukhus': 'Danderyds sjh',
          'Fridhemsplan': 'Fridhemspl.',
          'Solna centrum': 'Solna C',
          'Enskede gård': 'Enskede grd',
          'Västra skogen': 'Väst. skogen',
          'Rådmansgatan': 'Rådmansg.',
          'Midsommarkransen': 'Midsommarkr.',
          'Sundbyberg centrum': 'Sundbyberg C',
          'Medborgarplatsen': 'Medborgarpl.',
          'Hägerstensåsen': 'Hägerstens:en',
          'Östermalmstorg': 'Östermalmst.',
          'Mörby centrum': 'Mörby centr.',
          'Tekniska högskolan': 'Tekn. Högsk.',
          'Kungsträdgården': 'Kungsträdg.',
          'Skogskyrkogården': 'Skogskyrkog.',
          'Stockholms östra': 'Stockholm Ö',
          'Stockholm C': 'Stockholm C',
          'Farsta strand': 'Farsta str.'}


replace_list_destinations = [
            (" central", " C"),
            (" centraal", " C"),
            (" centrum", " C"),
            (" Central", " C"),
            (" Centraal", " C"),
            (" hauptbahnhof", " Hbf"),
            (" Hauptbahnhof", " Hbf"),
            
            (" Centrum", " C"),
            ("Kyrka", "K:a"),
            (" kyrka", " k:a"),
            (" Station", " Stn."),
            (" station", " stn."),
            (" sjukhuset", " sjh."),
            (" sjukhus", " sjh."),
            (" strand", " str."),
            (" flygplats", " fpl."),
            (" institutet", " inst."),
            ("hamnen", "h."),
            ("Norra", "N:a"),
            ("norra", "n:a"),
            ("Södra", "S:a"),
            ("södra", "s:a"),
            ("Östra", "Ö:a"),
            ("östra", "ö:a"),
            ("Västra", "V:a"),
            ("västra", "v:a"),
            ("ängen ", "äng. "),
            (" via ", " v "),
            ("torp ", "t. "),
            ("berget", "berg. "),
            ("linjen", "l. "),
            ("SkåneExpressen", "S-Exp."),
            ("Gustavsberg Lugnet", "Gustavsb. Lugn."),
            ]

html_decode = {"%C3A4":"ä", "%20": " ", "%21": "!", "%22": "\"", "%23": "#", "%24": "$", "%25": "%", "%26": "&", "%27": "'", "%28": "(", "%29": ")", "%2A": "*", "%2B": "+", "%2C": ",", "%2D": "-", "%2E": ".", "%2F": "/", "%30": "0", "%31": "1", "%32": "2", "%33": "3", "%34": "4", "%35": "5", "%36": "6", "%37": "7", "%38": "8", "%39": "9", "%3A": ":", "%3B": ";", "%3C": "<", "%3D": "=", "%3E": ">", "%3F": "?", "%40": "@", "%41": "A", "%42": "B", "%43": "C", "%44": "D", "%45": "E", "%46": "F", "%47": "G", "%48": "H", "%49": "I", "%4A": "J", "%4B": "K", "%4C": "L", "%4D": "M", "%4E": "N", "%4F": "O", "%50": "P", "%51": "Q", "%52": "R", "%53": "S", "%54": "T", "%55": "U", "%56": "V", "%57": "W", "%58": "X", "%59": "Y", "%5A": "Z", "%5B": "[", "%5C": "\\", "%5D": "]", "%5E": "^", "%5F": "_", "%60": "`", "%61": "a", "%62": "b", "%63": "c", "%64": "d", "%65": "e", "%66": "f", "%67": "g", "%68": "h", "%69": "i", "%6A": "j", "%6B": "k", "%6C": "l", "%6D": "m", "%6E": "n", "%6F": "o", "%70": "p", "%71": "q", "%72": "r", "%73": "s", "%74": "t", "%75": "u", "%76": "v", "%77": "w", "%78": "x", "%79": "y", "%7A": "z", "%7B": "{", "%7C": "|", "%7D": "}", "%7E": "~", "%E2%82%AC": "\u20ac", "%E2%80%9A": "\u201a", "%C6%92": "\u0192", "%E2%80%9E": "\u201e", "%E2%80%A6": "\u2026", "%E2%80%A0": "\u2020", "%E2%80%A1": "\u2021", "%CB%86": "\u02c6", "%E2%80%B0": "\u2030", "%C5%A0": "\u0160", "%E2%80%B9": "\u2039", "%C5%92": "\u0152", "%C5%BD": "\u017d", "%E2%80%98": "\u2018", "%E2%80%99": "\u2019", "%E2%80%9C": "\u201c", "%E2%80%9D": "\u201d", "%E2%80%A2": "\u2022", "%E2%80%93": "\u2013", "%E2%80%94": "\u2014", "%CB%9C": "\u02dc", "%E2%84": "\u2122", "%C5%A1": "\u0161", "%E2%80": "\u203a", "%C5%93": "\u0153", "%C5%B8": "\u0178", "%C2%A1": "\u00a1", "%C2%A2": "\u00a2", "%C2%A3": "\u00a3", "%C2%A4": "\u00a4", "%C2%A5": "\u00a5", "%C2%A6": "\u00a6", "%C2%A7": "\u00a7", "%C2%A8": "\u00a8", "%C2%A9": "\u00a9", "%C2%AA": "\u00aa", "%C2%AB": "\u00ab", "%C2%AD": "\u00ac", "%C2%AE": "\u00ae", "%C2%AF": "\u00af", "%C2%B0": "\u00b0", "%C2%B1": "\u00b1", "%C2%B2": "\u00b2", "%C2%B3": "\u00b3", "%C2%B4": "\u00b4", "%C2%B5": "\u00b5", "%C2%B6": "\u00b6", "%C2%B7": "\u00b7", "%C2%B8": "\u00b8", "%C2%B9": "\u00b9", "%C2%BA": "\u00ba", "%C2%BB": "\u00bb", "%C2%BC": "\u00bc", "%C2%BD": "\u00bd", "%C2%BE": "\u00be", "%C2%BF": "\u00bf", "%C3%80": "\u00c0", "%C3%81": "\u00c1", "%C3%82": "\u00c2", "%C3%83": "\u00c3", "%C3%84": "\u00c4", "%C3%85": "\u00c5", "%C3%86": "\u00c6", "%C3%87": "\u00c7", "%C3%88": "\u00c8", "%C3%89": "\u00c9", "%C3%8A": "\u00ca", "%C3%8B": "\u00cb", "%C3%8C": "\u00cc", "%C3%8D": "\u00cd", "%C3%8E": "\u00ce", "%C3%8F": "\u00cf", "%C3%90": "\u00d0", "%C3%91": "\u00d1", "%C3%92": "\u00d2", "%C3%93": "\u00d3", "%C3%94": "\u00d4", "%C3%95": "\u00d5", "%C3%96": "\u00d6", "%C3%97": "\u00d7", "%C3%98": "\u00d8", "%C3%99": "\u00d9", "%C3%9A": "\u00da", "%C3%9B": "\u00db", "%C3%9C": "\u00dc", "%C3%9D": "\u00dd", "%C3%9E": "\u00de", "%C3%9F": "\u00df", "%C3%A0": "\u00e0", "%C3%A1": "\u00e1", "%C3%A2": "\u00e2", "%C3%A3": "\u00e3", "%C3%A4": "\u00e4", "%C3%A5": "\u00e5", "%C3%A6": "\u00e6", "%C3%A7": "\u00e7", "%C3%A8": "\u00e8", "%C3%A9": "\u00e9", "%C3%AA": "\u00ea", "%C3%AB": "\u00eb", "%C3%AC": "\u00ec", "%C3%AD": "\u00ed", "%C3%AE": "\u00ee", "%C3%AF": "\u00ef", "%C3%B0": "\u00f0", "%C3%B1": "\u00f1", "%C3%B2": "\u00f2", "%C3%B3": "\u00f3", "%C3%B4": "\u00f4", "%C3%B5": "\u00f5", "%C3%B6": "\u00f6", "%C3%B7": "\u00f7", "%C3%B8": "\u00f8", "%C3%B9": "\u00f9", "%C3%BA": "\u00fa", "%C3%BB": "\u00fb", "%C3%BC": "\u00fc", "%C3%BD": "\u00fd", "%C3%BE": "\u00fe", "%C3%BF": "\u00ff", 
"%C4%8C":"\u010c",
"%C4%86":"\u0106",
"%C5%BD":"\u017d",
"%C4%90":"\u0110",
"%C5%A0":"\u0160",
"%C4%8D":"\u010d",
"%C4%87":"\u0107",
"%C5%BE":"\u017e",
"%C4%91":"\u0111",
"%C5%A1":"\u0161"}



settingstoml = {"password": "PASSWORD",
            "mystation": "MYSTATION",
            "mini":"0",
            "msg": "MSG",
            "brightness": "BRIGHTNESS",
            "listmode": "LISTMODE",
            "reset": "RESET",
            "maxdest": "MAXDEST",
            "scroll": "SCROLL", 
            "ssid": "SSID", 
            "offset": "OFFSET", 
            "server": "SERVER",
            "sleep": "SLEEP",
            "show_my_station":"SHOW_MY_STATION",
            "siteid":"SITEID",
            "METRO":"METRO",
            "SHIP":"SHIP",
            "BUS":"BUS",
            "TRAIN":"TRAIN",
            "TRAM":"TRAM",
            "direction": "DIRECTION",
            "show_msgs": "SHOW_MSGS",
            "buses_option":"BUSES_OPTION",
            "red":"RED",
            "green":"GREEN",
            "blue":"BLUE",
            "operator":"OPERATOR",
            "country":"COUNTRY",
            "listcolor":"LISTCOLOR",
            "language":"LANGUAGE",
            "color":"COLOR",
            }

settingstxt = {"password": "none",
            "mystation": "",
            
            "brightness": 0,
            "listmode": 0,
            "rotation":0,
            
            "maxdest": 8,
            "scroll": 0, 
            "ssid": "my_ssid", 
            "offset": 0, 
            "mini":0,
            "large_list":0,
            "show_line_id": 1,    # line ID in every list mode and the scroll view (was xs_line_id / multi_station_line_id)
            "show_clock_row":0,
            "clock_row_align":"center",
            "clock_row_color":"white",
            "dest_scroll":1,
            "dest_color": "orange",   # destination names in the list: white, gray or orange

            "dlr_scroll_delay": 15,
            "custom_scroll_show": 0,
            "custom_scroll_text": "",

            "dsa_api_provider": 1,
            "dsa_layout": 1,
            "dsa_summer_time": 0,

            "dk_api_key": "",

            "vbz_color": 1,

            "ubahn_countdown_style": 0,

            "clocktime": 0, 
            "list_icons": 0,    # vehicle icons in the list modes, not the scroll view (off as standard)
            "icon_color": "orange",   # their colour: white, gray, orange or amber (orange as standard)

            "user": "", 
            "data_host": "", 
            "data_port": 90, 
            "power": 20,        # no longer used: it was never applied at start, see tx_power
            "tx_power": 20,     # WiFi TX power (7-20), applied when the app starts
            "show_lines": [],
            "strip_dest": [],
            "dest_abbrev": [],
            "rt_indicator": 0, 
            "line_length": 3, 
            "mins":" min",      # "" on the XS board, see varinit
            "msgs_color":"white",

            "sleep": 0,
            "button_mode": 0,
            "show_my_station":0,
            "siteid":"00",
            "METRO":1,
            "SHIP":0,
            "BUS":0,
            "TRAIN":0,
            "TRAM":0,
            "direction": 0,
            "show_msgs": 0,
            "buses_option":0,
            "red":1,
            "green":1,
            "blue":1,
            "operator":"",
            "country":"se",
            "listcolor":0,        # line ID colour: orange (the text colour) as standard
            "listcolor_time":0,   # minutes colour: orange as standard
            "language":"en",
            "version":"2.99",
            "color":0,
            "long":0,
            "invert":0,
            "multiple":0,
            "merged_list":0,
            "timer": {"Monday":"", "Tuesday":"", "Wednesday":"", "Thursday":"", "Friday":"", "Saturday":"", "Sunday":""},
            "stations":{"1":{"mystation":"",
                             "siteid":"",
                             "METRO":1,
                             "SHIP":1,
                             "BUS":1,
                             "TRAIN":1,
                             "TRAM":1,
                             "direction": 0,
                            "show_msgs": 0,
                            "buses_option":0,
                            "red":1,
                            "green":1,
                            "blue":1,
                            "operator":"sl",
                            "country":"se",
                            "offset": 0, 
                            "active":True
                             },
                        "2":{"mystation":"T-Centralen",
                             "siteid":"9001",
                             "METRO":1,
                             "SHIP":1,
                             "BUS":1,
                             "TRAIN":1,
                             "TRAM":1,
                             "direction": 0,
                            "show_msgs": 0,
                            "buses_option":0,
                            "red":1,
                            "green":1,
                            "blue":1,
                            "operator":"sl",
                            "country":"se",
                            "offset": 0, 
                            "active":True},
                        "3":{"mystation":"0",
                             "siteid":"00",
                             "METRO":1,
                             "SHIP":1,
                             "BUS":1,
                             "TRAIN":1,
                             "TRAM":1,
                             "direction": 0,
                            "show_msgs": 0,
                            "buses_option":0,
                            "red":1,
                            "green":1,
                            "blue":1,
                            "operator":"sl",
                            "country":"se",
                            "offset": 0, 
                            "active":True}
               

            }
            }


weekday = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
month = {"Jan":1, "Feb":2, "Mar":3, "Apr":4, "May":5, "Jun":6, "Jul":7, "Aug":8, "Sep":9, "Oct":10, "Nov":11, "Dec":12}


language = {
            "en":{"settings":{
                              "font_mini":"List font",
                              "not_connected":"Not connected",
                              "title":"Settings",
                              "network":"Your WIFI",
                              "password":"Your password",
                              "station_display":"Station &amp; traffic types", "appearance":"Display &amp; appearance",
                              "_search":"Search",
                              "no_departures":"Number of departures",
                              "subway":"Subway",
                              "buses":"Buses",
                              "trains":"Trains",
                              "trams":"Trams",
                              "ships":"Ships",
                              "traffic_types":"Traffic types",
                              "hide_departures":"Hide within",
                              "direction":"Direction",
                              "brightness":"Brightness",
                              "scroll":"Scroll speed",
                              "list":"Show departures as a list",
                              "list_mode":"List",
                              "scroll_mode":"SL Scroll (Stockholm)",
                              "mode_label":"Display style",
                              "t_info":"Show traffic disruption messages",
                              "turn_off":"Turn off display when no departures",
                              "button_mode":"Button switches view instead of power",
                              "switch_mode":"Switch mode",
                              "turn_off_short":"Turn off",
                              "button_behavior_label":"Button behavior",
                              "show_station":"Periodically show station name",
                              "multiple":"Multiple stations",
                              "save":"Save",
                              "return":"Return",
                              "advanced":"Advanced",
                              "developer":"Developer",
                              "rotation":"Rotate display 90&deg;",
                              "width":"Display width",
                              "country":"Country",
                              "tone":"Text tone",
                              "orange":"Orange",
                              "yellow":"Yellow",
                              "white":"White",
                              "not_required":"not required",
                              "clear":"Clear",
                              "connect":"Connect",
                              "info":"Welcome to settings",
                              "low":"Low",
                              "no_data":"No data available",
                              "select_operator":"Select operator",
                              "invert":"Invert colors",
                              "operator":"OPERATOR",
                              "clocktime":"Show departure time instead of countdown",
                              "countdown":"Countdown",
                              "clock_time":"Clock time",
                              "time_label":"Time",
                              "rt_indicator":"Timetable indicator",
                              "power":"WiFi TX power (7-20)",
                              "show_lines":"Show only these lines",
                              "line_length":"Line ID length (0-8)",
                              "mins_label":"Minutes abbreviation",

                              "monday":"Monday",
                              "tuesday":"Tuesday",
                              "wednesday":"Wednesday",
                              "thursday":"Thursday",
                              "friday":"Friday",
                              "saturday":"Saturday",
                              "sunday":"Sunday",

                              "user":"E-mail",
                              "timer_title":"Display on/off schedule",

                              },
                              
                      
                      "display":{"your_settings":"Your settings:        ",
                                 "no_more_departures":"No departures",
                                 "check_connection":"Check your connection",
                                 "north_south":"Both directions",
                                 "north":"Direction 1",
                                 "south":"Direction 2",
                                 "_north_south":"Both directions",
                                 "_north":"Direction 1",
                                 "_south":"Direction 2",
                                 "new_version_available":"New version available: ",
                                 "sign":"Departures",
                                 "departures":" departures ",
                                 "hiding":"Hiding depts. within ",
                                 


                                 "settings":"Settings: ",
                                 "save":" ",
                                 "select_network":"Select network: ",

                                 "reboot":"Rebooting...",
                                 "updating":"Updating: ",
                                 "updating_file":"^ Updating file: ",
                                 "no_update":"No update available",
                                 "new_version":"New version: ",
                                 "try_again":"Try again - ",
                                 "checking_update":"Checking for updates...",


                                 "saving":"Saving...",
                                 "search_station":"Search station", "no_connection":"No connection", "data_error":"Data error",
                                 "wifi_step1":"1. Connect to WiFi", "wifi_step2":"2. Browse to",
                                 "searching":"Searching...",
                                 "no_update": "No update available",
                                 "dont_turn_off":"^ Do not turn off",
                                 "error":"Error",
                                 "connecting":"Connecting to:",

                                 "select_station":"Select station: "

                                 }}}
