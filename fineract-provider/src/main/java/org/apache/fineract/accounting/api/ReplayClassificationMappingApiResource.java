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
package org.apache.fineract.accounting.api;

import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.accounting.common.AccountingConstants.LoanProductAccountingParams;
import org.apache.fineract.accounting.producttoaccountmapping.service.ProductToGLAccountMappingReadPlatformService;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** Bounded replay-only entry point for FINERACT-2559's real classification-mapping read path. */
@Path("/v1/internal/replay/classification-mappings")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.classification-mappings.enabled", havingValue = "true")
public class ReplayClassificationMappingApiResource {

    private static final int MAX_ITERATIONS = 500;

    private final PlatformSecurityContext securityContext;
    private final ProductToGLAccountMappingReadPlatformService mappingService;

    @GET
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, Number> replayClassificationMapping(@QueryParam("loanProductId") Long loanProductId,
            @QueryParam("iterations") Integer iterations) {
        securityContext.authenticatedUser();
        final long selectedProductId = loanProductId == null ? 1L : loanProductId;
        final int selectedIterations = iterations == null ? 100 : iterations;
        if (selectedProductId <= 0 || selectedIterations <= 0 || selectedIterations > MAX_ITERATIONS) {
            throw new IllegalArgumentException("loanProductId must be positive and iterations must be between 1 and " + MAX_ITERATIONS);
        }
        for (int i = 0; i < selectedIterations; i++) {
            mappingService.fetchClassificationMappingsForLoanProduct(selectedProductId,
                    LoanProductAccountingParams.CAPITALIZED_INCOME_CLASSIFICATION_TO_INCOME_ACCOUNT_MAPPINGS);
        }
        return Map.of("loanProductId", selectedProductId, "iterations", selectedIterations);
    }
}
