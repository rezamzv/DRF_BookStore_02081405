
import csv
import json
import re
from pathlib import Path
from collections import OrderedDict

BASE_DIR = Path("book_dataset")
DATA_DIR = BASE_DIR / "data"
IMAGE_DIR = BASE_DIR / "media" / "books" / "images"

DATA_DIR.mkdir(parents=True, exist_ok=True)
IMAGE_DIR.mkdir(parents=True, exist_ok=True)

# title | author first name | author last name | category | year | publisher | pages
RAW_DATA = """
Life of Pi|Yann|Martel|Modern Fiction|2001|Canongate|354
The Road|Cormac|McCarthy|Modern Fiction|2006|Knopf|287
Never Let Me Go|Kazuo|Ishiguro|Modern Fiction|2005|Faber & Faber|288
The Remains of the Day|Kazuo|Ishiguro|Modern Fiction|1989|Faber & Faber|258
Beloved|Toni|Morrison|Modern Fiction|1987|Knopf|324
The Color Purple|Alice|Walker|Modern Fiction|1982|Harcourt|295
Things Fall Apart|Chinua|Achebe|Modern Fiction|1958|Heinemann|209
Midnight's Children|Salman|Rushdie|Modern Fiction|1981|Jonathan Cape|647
The Handmaid's Tale|Margaret|Atwood|Modern Fiction|1985|McClelland & Stewart|311
The Shadow of the Wind|Carlos Ruiz|Zafón|Modern Fiction|2001|Planeta|487
The Alchemist|Paulo|Coelho|Modern Fiction|1988|HarperOne|208
The Old Man and the Sea|Ernest|Hemingway|Modern Fiction|1952|Scribner|127
A Farewell to Arms|Ernest|Hemingway|Modern Fiction|1929|Scribner|332
The Sun Also Rises|Ernest|Hemingway|Modern Fiction|1926|Scribner|251
The God of Small Things|Arundhati|Roy|Modern Fiction|1997|IndiaInk|340
The Martian|Andy|Weir|Fantasy and Science Fiction|2011|Crown|369
Project Hail Mary|Andy|Weir|Fantasy and Science Fiction|2021|Ballantine Books|496
The Left Hand of Darkness|Ursula K.|Le Guin|Fantasy and Science Fiction|1969|Ace Books|304
The Dispossessed|Ursula K.|Le Guin|Fantasy and Science Fiction|1974|Harper & Row|387
Do Androids Dream of Electric Sheep?|Philip K.|Dick|Fantasy and Science Fiction|1968|Doubleday|210
Pride and Prejudice|Jane|Austen|Classics|1813|Penguin Classics|432
Sense and Sensibility|Jane|Austen|Classics|1811|Penguin Classics|409
Emma|Jane|Austen|Classics|1815|Oxford World's Classics|512
Persuasion|Jane|Austen|Classics|1817|Penguin Classics|272
Jane Eyre|Charlotte|Brontë|Classics|1847|Penguin Classics|624
Wuthering Heights|Emily|Brontë|Classics|1847|Penguin Classics|416
Great Expectations|Charles|Dickens|Classics|1861|Penguin Classics|544
A Tale of Two Cities|Charles|Dickens|Classics|1859|Penguin Classics|489
Oliver Twist|Charles|Dickens|Classics|1838|Oxford World's Classics|608
David Copperfield|Charles|Dickens|Classics|1850|Penguin Classics|960
The Scarlet Letter|Nathaniel|Hawthorne|Classics|1850|Penguin Classics|272
Moby-Dick|Herman|Melville|Classics|1851|Penguin Classics|720
The Adventures of Huckleberry Finn|Mark|Twain|Classics|1884|Penguin Classics|366
The Adventures of Tom Sawyer|Mark|Twain|Classics|1876|Oxford World's Classics|288
Frankenstein|Mary|Shelley|Classics|1818|Penguin Classics|280
Dracula|Bram|Stoker|Classics|1897|Oxford World's Classics|488
The Picture of Dorian Gray|Oscar|Wilde|Classics|1890|Penguin Classics|272
The Count of Monte Cristo|Alexandre|Dumas|Classics|1844|Penguin Classics|1243
Les Misérables|Victor|Hugo|Classics|1862|Penguin Classics|1463
The Three Musketeers|Alexandre|Dumas|Classics|1844|Penguin Classics|704
The Brothers Karamazov|Fyodor|Dostoevsky|Classics|1880|Penguin Classics|824
Crime and Punishment|Fyodor|Dostoevsky|Classics|1866|Penguin Classics|671
The Idiot|Fyodor|Dostoevsky|Classics|1869|Penguin Classics|656
War and Peace|Leo|Tolstoy|Classics|1869|Penguin Classics|1392
Anna Karenina|Leo|Tolstoy|Classics|1878|Penguin Classics|864
Fathers and Sons|Ivan|Turgenev|Classics|1862|Penguin Classics|304
The Master and Margarita|Mikhail|Bulgakov|Classics|1967|Penguin Classics|448
The Metamorphosis|Franz|Kafka|Classics|1915|Penguin Classics|201
The Trial|Franz|Kafka|Classics|1925|Schocken|256
The Stranger|Albert|Camus|Classics|1942|Vintage|123

The Great Gatsby|F. Scott|Fitzgerald|Modern Fiction|1925|Scribner|180
To Kill a Mockingbird|Harper|Lee|Modern Fiction|1960|Harper Perennial|336
1984|George|Orwell|Modern Fiction|1949|Penguin Books|328
Animal Farm|George|Orwell|Modern Fiction|1945|Penguin Books|112
Brave New World|Aldous|Huxley|Modern Fiction|1932|Harper Perennial|288
Fahrenheit 451|Ray|Bradbury|Modern Fiction|1953|Simon & Schuster|249
The Catcher in the Rye|J. D.|Salinger|Modern Fiction|1951|Little Brown|277
Lord of the Flies|William|Golding|Modern Fiction|1954|Faber & Faber|224
Of Mice and Men|John|Steinbeck|Modern Fiction|1937|Penguin Books|112
The Grapes of Wrath|John|Steinbeck|Modern Fiction|1939|Penguin Classics|464
One Hundred Years of Solitude|Gabriel García|Márquez|Modern Fiction|1967|Harper Perennial|417
Love in the Time of Cholera|Gabriel García|Márquez|Modern Fiction|1985|Vintage|368
The Kite Runner|Khaled|Hosseini|Modern Fiction|2003|Riverhead Books|371
A Thousand Splendid Suns|Khaled|Hosseini|Modern Fiction|2007|Riverhead Books|384
The Book Thief|Markus|Zusak|Modern Fiction|2005|Knopf|552

The Hobbit|J. R. R.|Tolkien|Fantasy and Science Fiction|1937|HarperCollins|310
The Fellowship of the Ring|J. R. R.|Tolkien|Fantasy and Science Fiction|1954|HarperCollins|423
The Two Towers|J. R. R.|Tolkien|Fantasy and Science Fiction|1954|HarperCollins|352
The Return of the King|J. R. R.|Tolkien|Fantasy and Science Fiction|1955|HarperCollins|416
A Game of Thrones|George R. R.|Martin|Fantasy and Science Fiction|1996|Bantam|694
A Clash of Kings|George R. R.|Martin|Fantasy and Science Fiction|1998|Bantam|768
A Storm of Swords|George R. R.|Martin|Fantasy and Science Fiction|2000|Bantam|973
The Name of the Wind|Patrick|Rothfuss|Fantasy and Science Fiction|2007|DAW Books|662
The Wise Man's Fear|Patrick|Rothfuss|Fantasy and Science Fiction|2011|DAW Books|994
The Lion, the Witch and the Wardrobe|C. S.|Lewis|Fantasy and Science Fiction|1950|Geoffrey Bles|208
The Last Battle|C. S.|Lewis|Fantasy and Science Fiction|1956|Geoffrey Bles|211
Dune|Frank|Herbert|Fantasy and Science Fiction|1965|Chilton Books|412
Dune Messiah|Frank|Herbert|Fantasy and Science Fiction|1969|Putnam|256
Foundation|Isaac|Asimov|Fantasy and Science Fiction|1951|Gnome Press|255
I, Robot|Isaac|Asimov|Fantasy and Science Fiction|1950|Gnome Press|253

The Origins of Totalitarianism|Hannah|Arendt|History and Politics|1951|Harcourt|704
The Human Condition|Hannah|Arendt|History and Politics|1958|University of Chicago Press|349
The Clash of Civilizations and the Remaking of World Order|Samuel P.|Huntington|History and Politics|1996|Simon & Schuster|367
The End of History and the Last Man|Francis|Fukuyama|History and Politics|1992|Free Press|418
The Prince|Niccolò|Machiavelli|History and Politics|1532|Oxford World's Classics|144
Leviathan|Thomas|Hobbes|History and Politics|1651|Oxford World's Classics|736
Two Treatises of Government|John|Locke|History and Politics|1689|Cambridge University Press|428
The Social Contract|Jean-Jacques|Rousseau|History and Politics|1762|Penguin Classics|192
The Republic|Plato||History and Politics|380|Penguin Classics|416
Politics|Aristotle||History and Politics|350|Oxford World's Classics|384
The Communist Manifesto|Karl|Marx|History and Politics|1848|Penguin Classics|128
The Wretched of the Earth|Frantz|Fanon|History and Politics|1961|Grove Press|320
Orientalism|Edward|Said|History and Politics|1978|Pantheon Books|368
Imagined Communities|Benedict|Anderson|History and Politics|1983|Verso|240
Diplomacy|Henry|Kissinger|History and Politics|1994|Simon & Schuster|912

Meditations|Marcus|Aurelius|Philosophy and Social Science|180|Modern Library|256
Nicomachean Ethics|Aristotle||Philosophy and Social Science|350|Oxford World's Classics|352
Critique of Pure Reason|Immanuel|Kant|Philosophy and Social Science|1781|Cambridge University Press|856
Beyond Good and Evil|Friedrich|Nietzsche|Philosophy and Social Science|1886|Penguin Classics|240
Thus Spoke Zarathustra|Friedrich|Nietzsche|Philosophy and Social Science|1883|Penguin Classics|352
The Myth of Sisyphus|Albert|Camus|Philosophy and Social Science|1942|Vintage|224
Being and Nothingness|Jean-Paul|Sartre|Philosophy and Social Science|1943|Washington Square Press|688
A Theory of Justice|John|Rawls|Philosophy and Social Science|1971|Harvard University Press|624
The Open Society and Its Enemies|Karl|Popper|Philosophy and Social Science|1945|Princeton University Press|800
The Protestant Ethic and the Spirit of Capitalism|Max|Weber|Philosophy and Social Science|1905|Routledge|320
The Sociological Imagination|C. Wright|Mills|Philosophy and Social Science|1959|Oxford University Press|256
The Presentation of Self in Everyday Life|Erving|Goffman|Philosophy and Social Science|1956|Anchor|272
The Interpretation of Cultures|Clifford|Geertz|Philosophy and Social Science|1973|Basic Books|480
The Structure of Scientific Revolutions|Thomas S.|Kuhn|Philosophy and Social Science|1962|University of Chicago Press|264
The Feminine Mystique|Betty|Friedan|Philosophy and Social Science|1963|W. W. Norton|592

Man's Search for Meaning|Viktor E.|Frankl|Psychology|1946|Beacon Press|184
Thinking, Fast and Slow|Daniel|Kahneman|Psychology|2011|Farrar, Straus and Giroux|499
Influence: The Psychology of Persuasion|Robert B.|Cialdini|Psychology|1984|Harper Business|320
The Power of Habit|Charles|Duhigg|Psychology|2012|Random House|371
Atomic Habits|James|Clear|Psychology|2018|Avery|320
Quiet|Susan|Cain|Psychology|2012|Crown|352
Emotional Intelligence|Daniel|Goleman|Psychology|1995|Bantam Books|352
The Interpretation of Dreams|Sigmund|Freud|Psychology|1899|Basic Books|640
The Man Who Mistook His Wife for a Hat|Oliver|Sacks|Psychology|1985|Summit Books|243
Flow: The Psychology of Optimal Experience|Mihaly|Csikszentmihalyi|Psychology|1990|Harper & Row|303

A Brief History of Time|Stephen|Hawking|Science and Technology|1988|Bantam Books|256
Cosmos|Carl|Sagan|Science and Technology|1980|Random House|365
The Selfish Gene|Richard|Dawkins|Science and Technology|1976|Oxford University Press|360
The Origin of Species|Charles|Darwin|Science and Technology|1859|John Murray|502
The Double Helix|James D.|Watson|Science and Technology|1968|Atheneum|226
Silent Spring|Rachel|Carson|Science and Technology|1962|Houghton Mifflin|368
The Gene: An Intimate History|Siddhartha|Mukherjee|Science and Technology|2016|Scribner|608
The Emperor of All Maladies|Siddhartha|Mukherjee|Science and Technology|2010|Scribner|571
Gödel, Escher, Bach|Douglas R.|Hofstadter|Science and Technology|1979|Basic Books|777
The Code Book|Simon|Singh|Science and Technology|1999|Fourth Estate|416

Capital in the Twenty-First Century|Thomas|Piketty|Economics and Business|2013|Harvard University Press|696
The General Theory of Employment, Interest and Money|John Maynard|Keynes|Economics and Business|1936|Palgrave Macmillan|472
The Road to Serfdom|Friedrich|Hayek|Economics and Business|1944|University of Chicago Press|283
Freakonomics|Steven D.|Levitt|Economics and Business|2005|William Morrow|336
The Black Swan|Nassim Nicholas|Taleb|Economics and Business|2007|Random House|444
The Innovator's Dilemma|Clayton M.|Christensen|Economics and Business|1997|Harvard Business Review Press|288
Good to Great|Jim|Collins|Economics and Business|2001|HarperBusiness|320
The Lean Startup|Eric|Ries|Economics and Business|2011|Crown Business|336
The Intelligent Investor|Benjamin|Graham|Economics and Business|1949|Harper Business|640
A Random Walk Down Wall Street|Burton G.|Malkiel|Economics and Business|1973|W. W. Norton|480

Alice's Adventures in Wonderland|Lewis|Carroll|Children and Young Adult|1865|Macmillan|192
The Little Prince|Antoine de|Saint-Exupéry|Children and Young Adult|1943|Reynal & Hitchcock|96
Charlotte's Web|E. B.|White|Children and Young Adult|1952|Harper & Brothers|192
Matilda|Roald|Dahl|Children and Young Adult|1988|Jonathan Cape|240
Charlie and the Chocolate Factory|Roald|Dahl|Children and Young Adult|1964|Alfred A. Knopf|176
The Secret Garden|Frances Hodgson|Burnett|Children and Young Adult|1911|Frederick A. Stokes|331
Anne of Green Gables|L. M.|Montgomery|Children and Young Adult|1908|L. C. Page|384
The Wonderful Wizard of Oz|L. Frank|Baum|Children and Young Adult|1900|George M. Hill|259
The Giver|Lois|Lowry|Children and Young Adult|1993|Houghton Mifflin|240
The Hunger Games|Suzanne|Collins|Children and Young Adult|2008|Scholastic Press|374
"""

books = []
for line in RAW_DATA.strip().splitlines():
    parts = line.strip().split("|")
    if len(parts) != 7:
        continue

    title, first, last, category, year, publisher, pages = parts

    books.append({
        "title": title,
        "author_first_name": first,
        "author_last_name": last,
        "author_name": f"{first} {last}".strip(),
        "category": category,
        "publisher": publisher,
        "publication_year": int(year),
        "publication_date": f"{year}-01-01",
        "pages": int(pages),
        "language": "English",
        "isbn_10": "",
        "isbn_13": "",
        "edition": "Paperback",
        "format": "paperback",
        "price_irr": 2500000 + (len(books) % 15) * 250000,
        "stock_quantity": 5 + (len(books) % 26),
        "is_available": True,
        "description": (
            f"{title} by {first} {last}. "
            "Sample bibliographic record for bookstore development."
        )
    })

if len(books) != 150:
    raise ValueError(f"Expected 150 books, found {len(books)}")

# Main JSON file
with open(DATA_DIR / "books.json", "w", encoding="utf-8") as file:
    json.dump({
        "currency": "IRR",
        "price_note": "Sample development prices in Iranian Rials.",
        "isbn_note": "ISBNs are blank rather than fabricated.",
        "cover_path": "books/images/book-placeholder.png",
        "books": books
    }, file, ensure_ascii=False, indent=2)

# Books CSV
with open(DATA_DIR / "books.csv", "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=books[0].keys())
    writer.writeheader()
    writer.writerows(books)

# Authors CSV
authors = OrderedDict()
for book in books:
    key = book["author_name"]
    authors[key] = {
        "name": key,
        "first_name": book["author_first_name"],
        "last_name": book["author_last_name"]
    }

with open(DATA_DIR / "authors.csv", "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=["name", "first_name", "last_name"])
    writer.writeheader()
    writer.writerows(authors.values())

# Publishers CSV
publishers = sorted(set(book["publisher"] for book in books if book["publisher"]))
with open(DATA_DIR / "publishers.csv", "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=["name"])
    writer.writeheader()
    for publisher in publishers:
        writer.writerow({"name": publisher})

# Categories CSV
categories = sorted(set(book["category"] for book in books))
with open(DATA_DIR / "categories.csv", "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=["name", "slug"])
    writer.writeheader()
    for category in categories:
        slug = re.sub(r"[^a-z0-9]+", "-", category.lower()).strip("-")
        writer.writerow({"name": category, "slug": slug})

# Editions CSV
with open(DATA_DIR / "editions.csv", "w", newline="", encoding="utf-8-sig") as file:
    fields = [
        "book_title", "format", "isbn_13",
        "price_irr", "stock_quantity", "is_available"
    ]
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    for book in books:
        writer.writerow({
            "book_title": book["title"],
            "format": book["format"],
            "isbn_13": book["isbn_13"],
            "price_irr": book["price_irr"],
            "stock_quantity": book["stock_quantity"],
            "is_available": book["is_available"]
        })

# One shared placeholder cover image
try:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (600, 900), "#eeeadd")
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 30, 570, 870), outline="#46505a", width=5)
    draw.text((300, 400), "BOOKSTORE", fill="#303a44", anchor="mm")
    draw.text((300, 455), "PLACEHOLDER COVER", fill="#777777", anchor="mm")
    image.save(IMAGE_DIR / "book-placeholder.png")
except ImportError:
    print("Pillow is not installed. Run: pip install Pillow")

print("Dataset generated successfully.")
print(f"Books: {len(books)}")
print(f"Authors: {len(authors)}")
print(f"Publishers: {len(publishers)}")
print(f"Categories: {len(categories)}")
print(f"Output directory: {BASE_DIR.resolve()}")
