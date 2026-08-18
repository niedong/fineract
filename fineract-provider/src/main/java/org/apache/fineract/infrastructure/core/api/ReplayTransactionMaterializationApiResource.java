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
package org.apache.fineract.infrastructure.core.api;

import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.apache.fineract.portfolio.delinquency.service.DelinquencyReadPlatformService;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** Bounded replay-only entry point for FINERACT-2234's loan-transaction materialization regression. */
@Path("/v1/internal/replay/transaction-materialization")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.transaction-materialization.enabled", havingValue = "true")
public class ReplayTransactionMaterializationApiResource {

    private static final int MAX_ITERATIONS = 200;

    private final PlatformSecurityContext securityContext;
    private final DelinquencyReadPlatformService delinquencyReadPlatformService;

    @GET
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, Object> replayTransactionMaterialization(@QueryParam("loanId") Long loanId,
            @QueryParam("iterations") Integer iterations) {
        securityContext.authenticatedUser();
        if (loanId == null || loanId <= 0) {
            throw new IllegalArgumentException("loanId must be a positive integer");
        }
        final int selectedIterations = iterations == null ? 10 : iterations;
        if (selectedIterations <= 0 || selectedIterations > MAX_ITERATIONS) {
            throw new IllegalArgumentException("iterations must be between 1 and " + MAX_ITERATIONS);
        }

        final Runtime runtime = Runtime.getRuntime();
        final long heapBefore = runtime.totalMemory() - runtime.freeMemory();
        final long started = System.nanoTime();
        LocalDate possibleNextRepaymentDate = null;
        for (int iteration = 0; iteration < selectedIterations; iteration++) {
            possibleNextRepaymentDate = delinquencyReadPlatformService.replayEarliestUnpaidInstallmentDate(loanId);
        }
        final Map<String, Object> result = new LinkedHashMap<>();
        result.put("loanId", loanId);
        result.put("iterations", selectedIterations);
        result.put("possibleNextRepaymentDate", possibleNextRepaymentDate);
        result.put("durationMs", TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started));
        result.put("heapUsedBeforeBytes", heapBefore);
        result.put("heapUsedAfterBytes", runtime.totalMemory() - runtime.freeMemory());
        return result;
    }
}
