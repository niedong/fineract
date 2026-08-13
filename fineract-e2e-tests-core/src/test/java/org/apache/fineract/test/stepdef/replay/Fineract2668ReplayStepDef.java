/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.test.stepdef.replay;

import static org.apache.fineract.client.feign.util.FeignCalls.ok;
import static org.assertj.core.api.Assertions.assertThat;

import feign.Headers;
import feign.RequestLine;
import feign.Response;
import io.cucumber.java.en.Given;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.When;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.apache.fineract.client.feign.FineractFeignClient;
import org.apache.fineract.client.models.PostClientsRequest;
import org.apache.fineract.client.models.PostClientsResponse;
import org.apache.fineract.client.models.PostLoansLoanIdRequest;
import org.apache.fineract.client.models.PostLoansRequest;
import org.apache.fineract.client.models.PostLoansResponse;
import org.apache.fineract.test.factory.ClientRequestFactory;
import org.apache.fineract.test.factory.LoanRequestFactory;

/**
 * Reproduces FINERACT-2668 through the historical tenant-wide lookup path of the loan repayment bulk-import workbook.
 * This deliberately exercises real Fineract API behavior instead of allocating synthetic memory.
 */
@Slf4j
@RequiredArgsConstructor
public class Fineract2668ReplayStepDef {

    private static final int MINIMUM_TEMPLATE_BYTES = 10_000;

    private final FineractFeignClient fineractClient;
    private final ClientRequestFactory clientRequestFactory;
    private final LoanRequestFactory loanRequestFactory;
    private final List<Long> clientIds = new ArrayList<>();
    private List<TemplateDownload> downloads = List.of();

    @Given("a FINERACT-2668 tenant with {int} clients and {int} active loans")
    public void seedTenant(int clientCount, int activeLoanCount) {
        clientCount = configuredCount("REPLAY_2668_CLIENT_COUNT", clientCount);
        activeLoanCount = configuredCount("REPLAY_2668_ACTIVE_LOAN_COUNT", activeLoanCount);
        assertThat(clientCount).isPositive();
        assertThat(activeLoanCount).isBetween(0, clientCount);

        long started = System.nanoTime();
        for (int i = 0; i < clientCount; i++) {
            PostClientsRequest request = clientRequestFactory.defaultClientCreationRequest();
            PostClientsResponse response = ok(() -> fineractClient.clients().createClient(request));
            clientIds.add(response.getClientId());
        }

        for (int i = 0; i < activeLoanCount; i++) {
            createActiveLoan(clientIds.get(i));
        }
        log.info("FINERACT-2668 tenant seeded: clients={}, activeLoans={}, elapsedMs={}", clientCount, activeLoanCount,
                elapsedMillis(started));
    }

    @When("{int} full loan repayment templates are downloaded concurrently")
    public void downloadTemplatesConcurrently(int downloadCount) {
        downloadCount = configuredCount("REPLAY_2668_DOWNLOAD_COUNT", downloadCount);
        assertThat(downloadCount).isPositive();
        LoanRepaymentTemplateApi templateApi = fineractClient.create(LoanRepaymentTemplateApi.class);
        ExecutorService executor = Executors.newFixedThreadPool(downloadCount);
        long started = System.nanoTime();
        try {
            List<CompletableFuture<TemplateDownload>> futures = new ArrayList<>();
            for (int i = 0; i < downloadCount; i++) {
                futures.add(CompletableFuture.supplyAsync(() -> downloadTemplate(templateApi), executor));
            }
            downloads = futures.stream().map(CompletableFuture::join).toList();
        } finally {
            executor.shutdownNow();
        }
        log.info("FINERACT-2668 full lookup downloads completed: count={}, elapsedMs={}, totalBytes={}", downloads.size(),
                elapsedMillis(started), downloads.stream().mapToLong(TemplateDownload::size).sum());
    }

    @Then("every FINERACT-2668 template contains the tenant lookup workbook")
    public void verifyDownloads() {
        assertThat(downloads).isNotEmpty().allSatisfy(download -> {
            assertThat(download.status()).isEqualTo(200);
            assertThat(download.size()).isGreaterThan(MINIMUM_TEMPLATE_BYTES);
        });
    }

    private void createActiveLoan(Long clientId) {
        PostLoansRequest createRequest = loanRequestFactory.defaultLoansRequest(clientId);
        PostLoansResponse createResponse = ok(() -> fineractClient.loans().calculateOrSubmitLoanApplication(createRequest, Map.of()));
        Long loanId = createResponse.getLoanId();

        PostLoansLoanIdRequest approveRequest = loanRequestFactory.defaultLoanApproveRequest();
        ok(() -> fineractClient.loans().handleCommandsLoan(loanId, approveRequest, Map.of("command", "approve")));

        PostLoansLoanIdRequest disburseRequest = loanRequestFactory.defaultLoanDisburseRequest();
        ok(() -> fineractClient.loans().handleCommandsLoan(loanId, disburseRequest, Map.of("command", "disburse")));
    }

    private TemplateDownload downloadTemplate(LoanRepaymentTemplateApi templateApi) {
        long started = System.nanoTime();
        Response response = templateApi.downloadWithTenantLookups();
        try (InputStream body = response.body().asInputStream()) {
            long size = body.transferTo(OutputStream.nullOutputStream());
            return new TemplateDownload(response.status(), size, elapsedMillis(started));
        } catch (IOException exception) {
            throw new IllegalStateException("Unable to read FINERACT-2668 repayment template response", exception);
        }
    }

    private static long elapsedMillis(long started) {
        return (System.nanoTime() - started) / 1_000_000;
    }

    private static int configuredCount(String variable, int defaultValue) {
        String configured = System.getenv(variable);
        return configured == null || configured.isBlank() ? defaultValue : Integer.parseInt(configured);
    }

    private interface LoanRepaymentTemplateApi {

        @RequestLine("GET v1/loans/repayments/downloadtemplate?dateFormat=dd%20MMMM%20yyyy&includeLookups=true")
        @Headers("Accept: application/vnd.ms-excel")
        Response downloadWithTenantLookups();
    }

    private record TemplateDownload(int status, long size, long durationMillis) {
    }
}
