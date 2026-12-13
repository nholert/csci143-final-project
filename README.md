# Twitter Clone — CSCI 143 Final Project

## Overview

This project is a Twitter clone built using Flask, PostgreSQL, and Docker. Users can browse historical tweets, create accounts, log in, publish tweets, and search for tweets with ranked results and spelling suggestions.

The production database contains approximately 2 million tweets collected between January 1 and January 10, 2021. Database indexes, including RUM and B-tree indexes, are used to optimize search and tweet retrieval. The website features a custom interface with Nunito typography and semi-transparent tweet cards.

## How to Run

### Development

Build and start the containers:

```bash
docker compose up -d --build
```

Load the historical tweet data:

```bash
bash load_data.sh dev
```

### Production

Build and start the production containers:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Load the historical tweet data:

```bash
bash load_data.sh prod
```

The application is accessible at http://localhost:2588.

Docker and Docker Compose must be installed, and the required
environment files must be configured before running the application.
The data loading commands assume access to the source Twitter database
and only need to be run for the initial data import.
