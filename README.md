# Airport API Service

[![CI](https://github.com/Barto516/airport-api-service/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/Barto516/airport-api-service/actions/workflows/ci.yml)

REST API for tracking flights between airports all over the world and booking
tickets, written in Django REST Framework.

![Flight list](docs/flights.png)

## Features

- Registration and login with an e-mail address and JWT tokens
- Countries, cities, airports, routes, airplanes, crew and flights managed by
  admins and readable for every logged-in user
- Searching flights by airport or city, date and available seats
- Booking up to 20 seats in one order, each seat can be sold only once, even
  when two people order it at the same moment
- Cancelling an order before departure, which frees its seats
- An airplane or a crew member cannot be on two overlapping flights
- Seats that are already sold cannot disappear when the airplane is changed
- Uploading airplane images
- Request limits and a login block after 5 wrong passwords
- Documentation in Swagger and ReDoc, admin panel at `/admin/`

## Technologies

Python 3.14, Django 6.1, Django REST Framework, PostgreSQL 17, Docker,
Simple JWT, drf-spectacular, django-filter, django-axes, GitHub Actions

## Database structure

![Database structure](docs/db-structure.png)

The diagram can be edited in [draw.io](https://app.diagrams.net/):
[docs/db-structure.drawio](docs/db-structure.drawio).

## Run with Docker

[Docker](https://www.docker.com/) should be installed.

```bash
git clone https://github.com/Barto516/airport-api-service.git
cd airport-api-service
cp .env.sample .env
docker compose up --build
```

Before using the project for anything more than trying it out, change
`DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` in the `.env` file.

The API is available at <http://127.0.0.1:8000/api/doc/swagger/>. To fill it
with airports and flights for the next 7 days, run in another terminal:

```bash
docker compose exec app python manage.py create_demo_data
```

## Run without Docker

Python 3.12 or newer and PostgreSQL should be installed. Create a database and
its owner in `psql`:

```sql
CREATE USER airport WITH PASSWORD 'your-password' CREATEDB;
CREATE DATABASE airport OWNER airport;
```

Then prepare the project:

```bash
git clone https://github.com/Barto516/airport-api-service.git
cd airport-api-service
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt
cp .env.sample .env
```

In the `.env` file set `POSTGRES_HOST=localhost` and `POSTGRES_PASSWORD` to the
password from the previous step, and run:

```bash
python manage.py migrate
python manage.py create_demo_data
python manage.py runserver
```

## Getting access

1. Create a user with `POST /api/user/register/`:

   ```json
   {"email": "user@example.com", "password": "your-password"}
   ```

2. Send the same data to `POST /api/user/token/` to get an `access` and a
   `refresh` token.
3. Send the access token in the header of every request:
   `Authorization: Bearer <access token>`. In Swagger click **Authorize** and
   paste the token into the `jwtAuth` field.
4. The access token is valid for 15 minutes. Get a new pair of tokens with
   `POST /api/user/token/refresh/`.

To click through the API in a browser, log in at
<http://127.0.0.1:8000/api-auth/login/> instead.

Only admins can change airports, airplanes and flights. Create an admin with:

```bash
docker compose exec app python manage.py createsuperuser
```

## Endpoints

| Endpoint | Description |
| --- | --- |
| `/api/user/register/` | Create a user |
| `/api/user/token/`, `refresh/`, `verify/` | Get, refresh and check tokens |
| `/api/user/logout/` | Cancel a refresh token |
| `/api/user/me/` | Show and change your profile |
| `/api/airport/countries/`, `cities/`, `airports/` | Locations |
| `/api/airport/routes/` | Connections between airports |
| `/api/airport/airplane-types/`, `airplanes/` | Airplanes |
| `/api/airport/airplanes/<id>/upload-image/` | Airplane image |
| `/api/airport/crew/` | Crew members |
| `/api/airport/flights/` | Flights with available seats |
| `/api/airport/orders/` | Your orders |
| `/api/doc/swagger/`, `/api/doc/redoc/` | Documentation |

Example of searching flights:

```
/api/airport/flights/?source=warsaw&destination=barcelona&date=2030-06-01&available=true
```

Example of an order:

```json
{
  "tickets": [
    {"row": 1, "seat": 1, "flight": 1},
    {"row": 1, "seat": 2, "flight": 1}
  ]
}
```

## Tests

```bash
docker compose exec app python manage.py test
```

Code style, migrations, tests, known vulnerabilities in dependencies and
starting the project with Docker are also checked by GitHub Actions after every
push.
