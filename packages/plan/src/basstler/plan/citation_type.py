"""
The kinds of work a Citation Style Language (CSL) item can describe.
"""

from __future__ import annotations

from enum import StrEnum

# %% citation types


class CitationType(StrEnum):
    """
    A CSL item's ``type``: every value version 1.0 of the CSL data schema accepts.
    """

    ARTICLE = "article"
    """
    An article not published in a journal, magazine or newspaper, such as a preprint.
    """

    ARTICLE_JOURNAL = "article-journal"
    """
    An article in an academic journal.
    """

    ARTICLE_MAGAZINE = "article-magazine"
    """
    An article in a magazine.
    """

    ARTICLE_NEWSPAPER = "article-newspaper"
    """
    An article in a newspaper.
    """

    BILL = "bill"
    """
    A proposed piece of legislation.
    """

    BOOK = "book"
    """
    A book or similar long published work.
    """

    BROADCAST = "broadcast"
    """
    A radio or television broadcast.
    """

    CHAPTER = "chapter"
    """
    A part of a book cited on its own.
    """

    CLASSIC = "classic"
    """
    A classical or historical work cited by a standard reference.
    """

    COLLECTION = "collection"
    """
    An archival collection.
    """

    DATASET = "dataset"
    """
    A dataset.
    """

    DOCUMENT = "document"
    """
    A document no other type fits.
    """

    ENTRY = "entry"
    """
    An entry in a database or another reference work.
    """

    ENTRY_DICTIONARY = "entry-dictionary"
    """
    An entry in a dictionary.
    """

    ENTRY_ENCYCLOPEDIA = "entry-encyclopedia"
    """
    An entry in an encyclopedia.
    """

    EVENT = "event"
    """
    An event, such as a conference.
    """

    FIGURE = "figure"
    """
    A figure or chart.
    """

    GRAPHIC = "graphic"
    """
    A visual work, such as a painting or photograph.
    """

    HEARING = "hearing"
    """
    A hearing before a legislative body.
    """

    INTERVIEW = "interview"
    """
    An interview.
    """

    LEGAL_CASE = "legal_case"
    """
    A court case.
    """

    LEGISLATION = "legislation"
    """
    An enacted piece of legislation.
    """

    MANUSCRIPT = "manuscript"
    """
    An unpublished manuscript.
    """

    MAP = "map"
    """
    A map.
    """

    MOTION_PICTURE = "motion_picture"
    """
    A film or video.
    """

    MUSICAL_SCORE = "musical_score"
    """
    A musical score.
    """

    PAMPHLET = "pamphlet"
    """
    A pamphlet or brochure.
    """

    PAPER_CONFERENCE = "paper-conference"
    """
    A paper in conference proceedings.
    """

    PATENT = "patent"
    """
    A patent.
    """

    PERFORMANCE = "performance"
    """
    A live performance.
    """

    PERIODICAL = "periodical"
    """
    A whole issue or run of a periodical.
    """

    PERSONAL_COMMUNICATION = "personal_communication"
    """
    A letter, email or other personal communication.
    """

    POST = "post"
    """
    A post on a forum or social network.
    """

    POST_WEBLOG = "post-weblog"
    """
    A post on a blog.
    """

    REGULATION = "regulation"
    """
    An administrative regulation.
    """

    REPORT = "report"
    """
    A report, such as a technical report or white paper.
    """

    REVIEW = "review"
    """
    A review of something other than a book.
    """

    REVIEW_BOOK = "review-book"
    """
    A review of a book.
    """

    SOFTWARE = "software"
    """
    A piece of software, such as a library or a repository.
    """

    SONG = "song"
    """
    A recorded piece of music.
    """

    SPEECH = "speech"
    """
    A speech or talk.
    """

    STANDARD = "standard"
    """
    A technical standard or specification.
    """

    THESIS = "thesis"
    """
    A thesis or dissertation.
    """

    TREATY = "treaty"
    """
    A treaty.
    """

    WEBPAGE = "webpage"
    """
    A web page, such as documentation.
    """
