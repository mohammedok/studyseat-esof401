# StudySeat | Library seat finder

A student has two hours between lectures and needs a quiet place to work with a laptop. They want to know whether a seat with an outlet is available before walking to the library.

## The room

The reference shows long, double-sided tables with central lighting, rows of bookshelves, support columns and open aisles. The proposed plan uses a wider, windowless room. Six tables sit in three sections, with four chairs on each side of a table. The main entrance is at the bottom of the map.

| Section | Seats | Intended use |
|---|---|---|
| Quiet study | Q1–Q16 | Individual work with minimal distractions |
| Main hall | M1–M16 | General reading and laptop work |
| Shared tables | T1–T16 | Students studying alongside others |

The 48 seats, 24 outlets and three sections are design assumptions. The schedule uses two-hour slots from 08:00 to 22:00 in Istanbul. The library has not supplied an official inventory, floor plan or opening schedule.

## Student journey

1. Choose a date and time. The map shows which seats are available for that session.
2. Choose **Quiet study** and switch on **Power outlet**. In the first row Q2 and Q4 meet both requirements. A lightning symbol identifies an outlet.
3. Select Q2. The page shows the area, study date, time and power access. The list view also spells out the seat status.
4. Review the choice, clear it or ask the app to suggest another matching seat. Confirm to create a reservation.
5. Save the booking reference and private cancellation code. Use **Cancel booking** with both details to release the seat before the session begins.

Each page load reads current reservations from PostgreSQL. The map cannot tell whether a person is physically sitting in a chair.

## What happens when students compete for a seat

Two students might select Q2 before either confirms. PostgreSQL allows just one active reservation for that seat, date and slot. The second student sees an alternative such as Q4 if it is still available. They must confirm the alternative.

During the later reliability exercise we will compare three situations. A fully booked session is a successful search with zero free seats. A competing reservation is a conflict. A database outage means the app cannot establish availability and should explicitly say so.
