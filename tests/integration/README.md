# Integration Tests

This directory contains integration tests that verify the interaction between different components of the moderation service.

## Test Categories

### 1. Database Integration Tests (`test_database_integration.py`)

Tests data integrity and concurrent write scenarios for the PostgreSQL database.

**Requirements:** 3.2, 10.1

**Test Coverage:**
- **Data Integrity Tests:**
  - Complete sample storage and retrieval
  - JSON field integrity (complex nested structures)
  - Optional fields handling
  - Unicode text handling
  - Query filter accuracy
  
- **Concurrent Write Tests:**
  - Concurrent inserts (sync and async)
  - Concurrent reads and writes
  - Transaction isolation

- **Edge Cases:**
  - Empty profile handling
  - Very long text
  - Boundary score values

### 2. Vector Retrieval Integration Tests (`test_vector_retrieval_integration.py`)

Tests the vector store integration for similarity search.

### 3. Intimacy Checker Integration Tests (`test_intimacy_checker_integration.py`)

Tests the complete workflow of the intimacy checker plugin.

### 4. API Integration Tests (`test_api_integration.py`)

Tests the FastAPI endpoints and request/response handling.

## Running Integration Tests

### Quick Test (SQLite)

By default, database integration tests use an in-memory SQLite database for fast testing:

```bash
# Run all integration tests
make test-integration

# Run specific test file
uv run pytest tests/integration/test_database_integration.py -v
```

**Note:** Concurrent write tests are skipped when using SQLite because SQLite doesn't support true concurrent access from multiple threads.

### Full Integration Test (PostgreSQL)

To run the complete integration test suite including concurrent write tests, you need a PostgreSQL instance:

1. **Start PostgreSQL** (using Docker):
   ```bash
   docker run -d \
     --name postgres-test \
     -e POSTGRES_PASSWORD=postgres \
     -e POSTGRES_DB=moderation_test \
     -p 5432:5432 \
     postgres:15
   ```

2. **Set the test database URL**:
   ```bash
   # Windows (PowerShell)
   $env:TEST_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/moderation_test"
   
   # Linux/Mac
   export TEST_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/moderation_test"
   ```

3. **Run the tests**:
   ```bash
   uv run pytest tests/integration/test_database_integration.py -v
   ```

4. **Clean up**:
   ```bash
   docker stop postgres-test
   docker rm postgres-test
   ```

### Using Docker Compose

You can also use docker-compose to start all required services:

```yaml
# docker-compose.test.yml
version: '3.8'
services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: moderation_test
    ports:
      - "5432:5432"
  
  redis:
    image: redis:7
    ports:
      - "6379:6379"
  
  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "6333:6333"
```

Then run:
```bash
docker-compose -f docker-compose.test.yml up -d
export TEST_DATABASE_URL="postgresql://postgres:postgres@localhost:5432/moderation_test"
make test-integration
docker-compose -f docker-compose.test.yml down
```

## Test Results

### Data Integrity Tests ✅

All data integrity tests pass with both SQLite and PostgreSQL:
- ✅ Complete sample storage and retrieval
- ✅ JSON field integrity
- ✅ Optional fields handling
- ✅ Unicode text handling
- ✅ Query filter accuracy

### Concurrent Write Tests ⚠️

Concurrent write tests require PostgreSQL:
- ⏭️ Skipped with SQLite (not supported)
- ✅ Pass with PostgreSQL

### Edge Cases ✅

All edge case tests pass:
- ✅ Empty profile handling
- ✅ Very long text
- ✅ Boundary scores

## Continuous Integration

For CI/CD pipelines, use the PostgreSQL setup:

```yaml
# .github/workflows/test.yml example
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: moderation_test
        ports:
          - 5432:5432
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    
    steps:
      - uses: actions/checkout@v3
      - name: Run integration tests
        env:
          TEST_DATABASE_URL: postgresql://postgres:postgres@localhost:5432/moderation_test
        run: |
          make test-integration
```

## Troubleshooting

### Connection Refused

If you get "connection refused" errors:
1. Check that PostgreSQL is running: `docker ps`
2. Verify the port is correct: `5432`
3. Check firewall settings

### Permission Denied

If you get permission errors:
1. Ensure the database user has CREATE TABLE permissions
2. Check that the database exists: `psql -U postgres -l`

### Slow Tests

If tests are slow:
1. Use SQLite for quick local testing
2. Use PostgreSQL only for full integration testing
3. Consider using a local PostgreSQL instance instead of Docker for better performance
