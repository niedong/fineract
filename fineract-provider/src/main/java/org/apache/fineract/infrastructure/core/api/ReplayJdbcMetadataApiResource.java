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
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** Bounded replay-only entry point for FINERACT-2181's pgjdbc getCrossReference regression. */
@Path("/v1/internal/replay/jdbc-cross-reference")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.jdbc-metadata.enabled", havingValue = "true")
public class ReplayJdbcMetadataApiResource {

    private static final int MAX_RELATIONS = 500;
    private static final String FOREIGN_KEY_PAIRS = """
            SELECT DISTINCT ccu.table_schema, ccu.table_name, tc.table_schema, tc.table_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_schema = tc.constraint_schema AND ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = ?
            ORDER BY ccu.table_name, tc.table_name
            LIMIT ?
            """;

    private final PlatformSecurityContext securityContext;
    private final DataSource dataSource;

    @GET
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, Object> replayJdbcMetadata(@QueryParam("schema") String schema, @QueryParam("maxRelations") Integer maxRelations)
            throws SQLException {
        securityContext.authenticatedUser();
        final String selectedSchema = schema == null ? "public" : schema;
        final int selectedMaximum = maxRelations == null ? 300 : maxRelations;
        if (!selectedSchema.matches("[A-Za-z_][A-Za-z0-9_]{0,62}") || selectedMaximum <= 0 || selectedMaximum > MAX_RELATIONS) {
            throw new IllegalArgumentException("schema is invalid or maxRelations is outside 1.." + MAX_RELATIONS);
        }

        final long started = System.nanoTime();
        int rows = 0;
        final List<ForeignKeyPair> pairs = new ArrayList<>();
        try (Connection connection = dataSource.getConnection()) {
            try (PreparedStatement statement = connection.prepareStatement(FOREIGN_KEY_PAIRS)) {
                statement.setString(1, selectedSchema);
                statement.setInt(2, selectedMaximum);
                try (ResultSet resultSet = statement.executeQuery()) {
                    while (resultSet.next()) {
                        pairs.add(new ForeignKeyPair(resultSet.getString(1), resultSet.getString(2), resultSet.getString(3),
                                resultSet.getString(4)));
                    }
                }
            }
            final String catalog = connection.getCatalog();
            for (ForeignKeyPair pair : pairs) {
                try (ResultSet resultSet = connection.getMetaData().getCrossReference(catalog, pair.primarySchema(), pair.primaryTable(),
                        catalog, pair.foreignSchema(), pair.foreignTable())) {
                    while (resultSet.next()) {
                        rows++;
                    }
                }
            }
            return Map.of("driverName", connection.getMetaData().getDriverName(), "driverVersion",
                    connection.getMetaData().getDriverVersion(), "schema", selectedSchema, "relations", pairs.size(), "metadataRows", rows,
                    "durationMs", TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started));
        }
    }

    private record ForeignKeyPair(String primarySchema, String primaryTable, String foreignSchema, String foreignTable) {
    }
}
