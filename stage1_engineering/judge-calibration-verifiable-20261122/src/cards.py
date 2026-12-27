"""Prompt-only authoring. B fields are semantic facts; V entity relations are held out whole."""
# qa2 row, original-task topic anchors (OR), JSON field, substantive question, qualifying value patterns (AND),
# conservative evidence of the facet in original prose (any -> abstain, even without the JSON field).
B=[
(45,'scot|highland|burns','burns_supper','Explain which Scottish poet a Burns supper commemorates.',['robert burns','honou?r|celebrat|commemorat|poet'],'robert burns|burns night|burns supper'),
(197,'ocean|sea|submersible','pressure_effect','Explain what happens to water pressure as depth increases.',['pressur','increas|rises|greater','depth|deeper'],'pressure'),
(207,'jfet|junction|gate|field.effect','reverse_bias','Explain how increasing gate reverse bias changes the conducting channel.',['channel','narrow|constrict|smaller|pinch'],'narrow|constrict|pinch'),
(216,'hanukkah|candle|menorah','shamash_role','Explain the specific role of the shamash candle.',['light|kindl','other|remaining|rest'],'shamash|shammash|helper candle'),
(257,'zanzibar|stone town|slave','ocean_trade','Identify the ocean that connected the local trading routes and explain its role.',['indian ocean','trade|route|network'],'indian ocean'),
(411,'profil|optimi','hot_path','Explain why the compiler gives frequently executed paths priority.',['frequent|hot|common','time|performance|speed|cost'],'hot path|frequently executed|hot code'),
(716,'compost|worm','worm_bedding','Describe the moisture of suitable worm bedding using a sponge as a practical comparison.',['sponge','wrung|damp|moist|squeez'],'sponge'),
(775,'magna carta|king john|charter','charter_location','Identify the place where King John granted the charter in 1215 in a complete sentence.',['runnymede','john|charter|magna carta'],'runnymede'),
(858,'css|div|center|centre','flex_cross_axis','Explain how to center the child along the cross axis of a flex container.',['align.items','center|centre','cross|axis'],'align.items'),
(910,'brisket|smok','rest_reason','Explain what resting the brisket does for the meat juices before slicing.',['juice|moisture','redistribut|reabsorb|settle'],'redistribut|reabsorb|juices.{0,20}settle'),
(1080,'emacs|editor','extension_language','Identify the Lisp dialect used to extend the editor and describe its role.',['emacs lisp|elisp','extend|extens|custom|function'],'emacs lisp|elisp'),
(1154,'induct|magnet|current','energy_storage','Name the physical field in which the inductor stores energy.',['magnetic field','stor|energ'],'magnetic field'),
(1329,'dropbox|google drive|onedrive','office_integration','Identify which service integrates with Microsoft 365 and explain how.',['onedrive','microsoft 365|office','integrat|sync|edit|share|collaborat'],'microsoft 365|office'),
(1342,'derivative|differentiat|chain rule','worked_derivative','Give the derivative of sin(x squared), explaining the inner factor.',['cos','2\s*\*?\s*x|2\s*times\s*x|twice'],'cos'),
(2432,'anno domini|calendar|year','latin_expansion','Explain the Latin expansion of AD and its English translation.',['anno domini','year of (?:our|the) lord'],'year of (?:our|the) lord'),
(4578,'hash|peer|distribut','lookup_key','Explain what a key is hashed to and how it identifies a responsible node.',['hash|identifier','node|peer','responsib|locat|route|clos'],'responsib|keyspace|key space|closest')]
# Named entities are required as part of a relevant factual relation, never repeated or counted.
V=[
(18,'python|dictionar','CPython','Explain the distinction between the CPython 3.6 behavior and the Python 3.7 language guarantee.',r'cpython',r'3\.6',r'order|implement'),
(391,'mamluk|egypt','Cairo','Explain the role of Cairo as the sultanate’s capital.',r'cairo',r'capital',r'mamluk|sultan|egypt'),
(773,'pyqt|thread|gui','QThread','Explain what QThread is used for in this GUI.',r'qthread',r'thread|worker',r'background|block|gui|task'),
(1586,'tiger|bengal','Sundarbans','Describe the Sundarbans as Bengal tiger habitat.',r'sundarbans',r'mangrove|habitat|forest',r'tiger'),
(2847,'triangle|pythagor|hypotenuse','Euclid','In a factual aside identify the work in which Euclid gives the classical proof.',r'euclid',r'elements',r'proof|theorem|proposition'),
(2919,'pandas|dataframe|dictionary','DataFrame.from_dict','Explain how pandas DataFrame.from_dict constructs a table from the dictionary.',r'from_dict',r'dictionar|dict\b',r'dataframe|table|construct|creat'),
(3060,'banff|hiking|canoe|trail','Lake Louise','Describe an outdoor activity available at Lake Louise.',r'lake louise',r'canoe|canoei|paddl|hik|skate|ski',r'lake|trail'),
(4258,'eiffel|tower|paris','Champ de Mars','Identify the Champ de Mars as the site of the Eiffel Tower.',r'champ de mars',r'eiffel tower|the tower',r'locat|stand|sit|built|on the')]
