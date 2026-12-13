# Pass the Pop

A party word game for a group of friends, played in any web browser. Everyone sees the same category, like "Name a movie", "City in Italy" or "Name a Pokémon". Whoever holds the balloon has a few seconds to type an answer that fits, and then the balloon moves to the next player with a fresh timer. If the time runs out while you're holding it, the balloon pops and you lose a heart. The last player with hearts left wins.

A category keeps going around the circle, so the more answers your group can think of, the longer it lasts. It changes when:

- play gets back to the first player who popped in it (that player starts the next category), or
- everyone has had their set number of turns in it (6 by default).

Rarer answers score more points, and each rarity has its own color: Common 10 (cream), Decent 30 (green), Rare 60 (blue), Very rare 85 (purple) and One of a kind 100 (gold on black). Points add up to extra hearts.

## Playing

1. One person opens the game link, types a name and presses Create a room.
2. Everyone else opens the same link, types the four-letter room code and presses Join.
3. The host picks the settings and presses Start: hearts, points for a new heart, time per turn (5 to 30 seconds), turns each before a new category, and which kinds of prompts to use.

Two kinds of prompts are off by default:

- "Harder twists" adds letter rules like "Name a fruit that starts with P", word patterns like "Word that starts with T and ends with Y", and niche topics. The game only keeps ones where most players can still name several answers, so they stay about equally hard.
- "Expert" holds the rest: word puzzles like "Word of 4+ letters using only the letters in CREATURES", and prompts like "City in Zambia" that few people can answer more than once.

You can type your next answer while others play. Press Enter or Ready, and it goes in the moment the balloon reaches you. If someone else says it first, the game tells you to think of another.

Each player uses their own device. Nobody needs an account. You can also practice alone against bots.

## Answers that aren't on the lists

The game checks answers against built-in lists: about 170,000 English words, 200 countries and their capitals, 31,000 cities with 15,000 or more people (including names in other languages, so "Firenze" counts as Florence), 6,800 first names, and about 62,000 answers in 275 categories. The big categories come from Wikidata: about 4,000 movies, 3,600 TV shows, 2,900 video games, every Pokémon, and thousands of singers, bands, actors and athletes. Some categories combine others, like "Name an animal", "Name a food" or "Name a famous person". With the default settings there are about 650 broad prompts. "Harder twists" adds about 2,500 more, and "Expert" another 2,500. The game remembers which prompts each device has seen recently and avoids repeating them.

If someone types an answer that isn't on a list but might still be right, the other players can vote on it. The timer pauses for up to 12 seconds. A majority yes counts the answer as Decent (+30). A tie, or no votes, means it doesn't count. The host can turn voting off in the lobby. On each turn, a player can send at most two answers to a vote.

When the game is opened inside Claude, Claude can judge these answers instead. Everywhere else, the group vote does the job.

## Setting up your own copy

The game is one web page, `index.html`, plus the word lists in `data/`. For online play it needs a free Firebase Realtime Database, which passes moves between players.

### Firebase

1. Go to console.firebase.google.com and create a project. Google Analytics can be turned off. School Google accounts often can't create projects, so you may need a personal account.
2. Open Build, then Realtime Database, and press Create Database. Pick a location and start in locked mode.
3. On the Rules tab, replace everything with the contents of `database.rules.json` and press Publish.
4. Open Project settings (the gear icon), scroll to Your apps, and add a Web app. Hosting isn't needed.
5. Firebase shows a `firebaseConfig` block. Copy its values into a file named `firebase-config.json` in the same shape as `firebase-config.example.json`.

These config values are meant to be public: every Firebase website includes them. The database rules are what keep it safe. They only allow small player records inside game rooms, and players remove their own record when they leave.

### GitHub Pages

1. Put the files in a public GitHub repository.
2. In the repository, open Settings, then Pages. Under Build and deployment, choose Deploy from a branch, pick `main` and `/ (root)`, and save.
3. After a minute the game is at `https://<your-username>.github.io/<repository-name>/`.
4. Change the site address in `sitemap.xml` and in the `canonical` and `og:` lines at the top of `index.html` to your own. Those lines are what search engines and link previews read.

Open the link on a school device before game day. Some school networks block certain sites, and the game needs `github.io`, `gstatic.com` and `firebaseio.com`.

### Testing on your computer

Run `python3 -m http.server` in this folder and open `http://localhost:8000`. Without a `firebase-config.json` the page runs in test mode: open it in two tabs to play against yourself.

## Rebuilding the word lists

`tools/build_data.py` builds `data/` from the source downloads, which are kept in `raw/` and aren't included here. `tools/fetch_lists.py` downloads the Wikidata and PokéAPI lists into `raw/`:

```
python3 tools/fetch_lists.py raw
python3 tools/build_data.py raw tools/classic_base.js tools/classic_extra.txt data
```

Hand-made categories live in `tools/classic_extra.txt`; the top of that file explains the format. The build also counts how many well-known answers each word and city prompt has (common words, and cities that are very big or often mentioned in English). The game uses those counts to sort prompts into "Harder twists" and "Expert".

## Where the answers come from

- English words and how common they are: [wordfreq](https://github.com/rspeer/wordfreq) by Robyn Speer, CC BY-SA 4.0. Because of this, the word files in `data/` are shared under CC BY-SA 4.0 too.
- Word list: ENABLE, public domain.
- Rhymes: the CMU Pronouncing Dictionary, BSD-style license.
- Countries, capitals and cities: [GeoNames](https://www.geonames.org/), CC BY 4.0.
- First names: US Social Security Administration baby-name data, public domain.
- Movies, TV shows, video games, songs, books, car models, music, actors, athletes and comic characters: [Wikidata](https://www.wikidata.org/), CC0. Familiarity comes from how many Wikipedia languages cover each one.
- Pokémon names: [PokéAPI](https://pokeapi.co/).
- Category ideas: the breadth of prompts was modeled on broad daily trivia games, and the prompts and answer lists were written for this game.
