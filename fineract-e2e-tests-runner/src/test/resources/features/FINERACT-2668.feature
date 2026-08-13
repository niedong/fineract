@Replay @FINERACT-2668
Feature: FINERACT-2668 loan repayment template memory regression

  Scenario: Full repayment templates load tenant-wide clients and active loans into memory
    Given a FINERACT-2668 tenant with 800 clients and 80 active loans
    When 8 full loan repayment templates are downloaded concurrently
    Then every FINERACT-2668 template contains the tenant lookup workbook
